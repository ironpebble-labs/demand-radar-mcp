#!/usr/bin/env python3
"""DemandRadar — Zero-dependency local micro-app demand pipeline & deterministic opportunity scorer.

Ingests public developer pain signals (GitHub Issues, Hacker News, or local JSON/CSV),
deduplicates them into local SQLite, scores micro-app feasibility (0-100), and exports
clean Markdown, JSON, or CSV shortlists. Zero third-party Python dependencies.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sqlite3
import sys
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

USER_AGENT = "DemandRadar-MCP/1.0 (+https://ironpebblelabs.com/p/demand-radar-mcp)"

PAIN_KEYWORDS = (
    "feature request",
    "workaround",
    "missing",
    "support",
    "exclude",
    "allow-failure",
    "cli",
    "plugin",
    "linter",
    "validator",
    "export",
    "migrate",
    "automation",
    "guardrail",
    "accessibility",
    "webhook",
    "template",
    "backup",
    "audit",
    "converter",
)

SELF_SERVE_KEYWORDS = (
    "github actions",
    "terraform",
    "opentofu",
    "wordpress",
    "vscode",
    "chrome extension",
    "cli",
    "mcp",
    "docker",
    "postgres",
    "sqlite",
    "kubernetes",
    "ci/cd",
    "yaml",
    "json",
    "csv",
    "markdown",
    "playwright",
)

HIGH_MAINTENANCE_PENALTIES = (
    "social network",
    "marketplace",
    "two-sided",
    "dating app",
    "crypto exchange",
    "hardware",
    "physical shipping",
    "live coaching",
)


@dataclass
class DemandSignal:
    source: str
    url: str
    title: str
    category: str = "general"
    engagement: int = 0
    comments: int = 0
    summary: str = ""
    tags: list[str] | None = None


@dataclass
class ScoredOpportunity:
    id: int
    source: str
    url: str
    title: str
    category: str
    engagement: int
    comments: int
    summary: str
    tags: list[str]
    score: int
    breakdown: dict[str, int]
    created_at: str


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url.strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/") or "/"
    # Preserve semantic query params (like HN ?id=...) while stripping tracking params
    tracking_exact = {"ref", "fbclid", "gclid"}
    kept_q = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in tracking_exact and not k.lower().startswith(("utm_", "mc_"))
    ]
    kept_q.sort()
    query = urllib.parse.urlencode(kept_q)
    return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))


def score_signal(signal: DemandSignal) -> tuple[int, dict[str, int]]:
    """Deterministic 0-100 micro-app opportunity rubric (zero LLM required)."""
    text = f"{signal.title} {signal.summary} {' '.join(signal.tags or [])}".lower()

    # 1. Engagement velocity (0-30): monotonic logarithmic scale on reactions/upvotes + comments
    eng_raw = max(0, int(signal.engagement)) + max(0, int(signal.comments)) * 2
    engagement_score = min(30, max(4, int(round(math.log1p(eng_raw) * 4.5)))) if eng_raw > 0 else 4

    # 2. Problem & workflow clarity (0-25): explicit pain/utility intent
    pain_hits = sum(1 for kw in PAIN_KEYWORDS if kw in text)
    clarity_score = min(25, 8 + pain_hits * 4)

    # 3. Self-serve & organic distribution fit (0-25): developer/ecosystem anchor
    eco_hits = sum(1 for kw in SELF_SERVE_KEYWORDS if kw in text)
    distribution_score = min(25, 7 + eco_hits * 5)

    # 4. Solo-build scope & maintenance fit (0-20): penalize high-ops/two-sided traps
    penalties = sum(1 for kw in HIGH_MAINTENANCE_PENALTIES if kw in text)
    scope_score = max(0, 18 - penalties * 8)
    if len(signal.title) >= 18:
        scope_score = min(20, scope_score + 2)

    breakdown = {
        "engagement": engagement_score,
        "problem_clarity": clarity_score,
        "organic_distribution": distribution_score,
        "solo_scope_fit": scope_score,
    }
    total = max(0, min(100, sum(breakdown.values())))
    return total, breakdown


class DemandStore:
    """Single-file SQLite store with URL deduplication and deterministic scoring."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS opportunities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    url TEXT NOT NULL,
                    canonical_url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'general',
                    engagement INTEGER NOT NULL DEFAULT 0,
                    comments INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    score INTEGER NOT NULL DEFAULT 0,
                    breakdown_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_opp_score ON opportunities(score DESC)")

    def upsert_signals(self, signals: list[DemandSignal]) -> dict[str, int]:
        inserted = 0
        updated = 0
        now = utc_now()
        with self._connect() as conn:
            for sig in signals:
                if not sig.url.strip() or not sig.title.strip():
                    continue
                canon = normalize_url(sig.url)
                score, breakdown = score_signal(sig)
                tags = sorted({t.strip().lower() for t in (sig.tags or []) if t.strip()})
                existing = conn.execute(
                    "SELECT id FROM opportunities WHERE canonical_url = ?",
                    (canon,),
                ).fetchone()
                if existing:
                    conn.execute(
                        """
                        UPDATE opportunities
                        SET title = ?, category = ?, engagement = MAX(engagement, ?),
                            comments = MAX(comments, ?), summary = CASE WHEN length(?) > length(summary) THEN ? ELSE summary END,
                            tags_json = ?, score = ?, breakdown_json = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            sig.title.strip(),
                            sig.category.strip() or "general",
                            int(sig.engagement),
                            int(sig.comments),
                            sig.summary.strip(),
                            sig.summary.strip(),
                            json.dumps(tags),
                            score,
                            json.dumps(breakdown),
                            now,
                            int(existing["id"]),
                        ),
                    )
                    updated += 1
                else:
                    conn.execute(
                        """
                        INSERT INTO opportunities (
                            source, url, canonical_url, title, category,
                            engagement, comments, summary, tags_json,
                            score, breakdown_json, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            sig.source.strip() or "manual",
                            sig.url.strip(),
                            canon,
                            sig.title.strip(),
                            sig.category.strip() or "general",
                            int(sig.engagement),
                            int(sig.comments),
                            sig.summary.strip(),
                            json.dumps(tags),
                            score,
                            json.dumps(breakdown),
                            now,
                            now,
                        ),
                    )
                    inserted += 1
        return {"inserted": inserted, "updated": updated}

    def query(
        self,
        *,
        category: str | None = None,
        query_text: str | None = None,
        min_score: int = 0,
        limit: int = 25,
    ) -> list[ScoredOpportunity]:
        sql = "SELECT * FROM opportunities WHERE score >= ?"
        params: list[Any] = [int(min_score)]
        if category:
            sql += " AND lower(category) = lower(?)"
            params.append(category.strip())
        if query_text:
            like = f"%{query_text.strip().lower()}%"
            sql += " AND (lower(title) LIKE ? OR lower(summary) LIKE ? OR lower(tags_json) LIKE ?)"
            params.extend([like, like, like])
        sql += " ORDER BY score DESC, engagement DESC, id DESC LIMIT ?"
        params.append(max(1, min(200, int(limit))))

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            ScoredOpportunity(
                id=int(r["id"]),
                source=str(r["source"]),
                url=str(r["url"]),
                title=str(r["title"]),
                category=str(r["category"]),
                engagement=int(r["engagement"]),
                comments=int(r["comments"]),
                summary=str(r["summary"]),
                tags=json.loads(r["tags_json"] or "[]"),
                score=int(r["score"]),
                breakdown=json.loads(r["breakdown_json"] or "{}"),
                created_at=str(r["created_at"]),
            )
            for r in rows
        ]

    def get_by_id(self, opp_id: int) -> ScoredOpportunity | None:
        with self._connect() as conn:
            r = conn.execute("SELECT * FROM opportunities WHERE id = ?", (int(opp_id),)).fetchone()
        if not r:
            return None
        return ScoredOpportunity(
            id=int(r["id"]),
            source=str(r["source"]),
            url=str(r["url"]),
            title=str(r["title"]),
            category=str(r["category"]),
            engagement=int(r["engagement"]),
            comments=int(r["comments"]),
            summary=str(r["summary"]),
            tags=json.loads(r["tags_json"] or "[]"),
            score=int(r["score"]),
            breakdown=json.loads(r["breakdown_json"] or "{}"),
            created_at=str(r["created_at"]),
        )


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 15.0) -> Any:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def fetch_github_feature_issues(
    query: str,
    *,
    min_reactions: int = 25,
    limit: int = 10,
    category: str = "github",
    github_token: str | None = None,
) -> list[DemandSignal]:
    """Fetch high-reaction open GitHub issues from the public Search API."""
    q = f"{query} is:issue is:open reactions:>={int(min_reactions)}"
    params = urllib.parse.urlencode({"q": q, "sort": "reactions-+1", "order": "desc", "per_page": min(30, limit)})
    headers = {"Accept": "application/vnd.github+json"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"
    data = _http_get_json(f"https://api.github.com/search/issues?{params}", headers=headers)
    results: list[DemandSignal] = []
    for item in (data.get("items") or [])[:limit]:
        rx = item.get("reactions") or {}
        thumbs = int(rx.get("+1") or rx.get("total_count") or 0)
        labels = [str(lb.get("name") or "") for lb in (item.get("labels") or []) if isinstance(lb, dict)]
        body = re.sub(r"\s+", " ", str(item.get("body") or "")).strip()[:280]
        results.append(
            DemandSignal(
                source="github_issues",
                url=str(item.get("html_url") or ""),
                title=str(item.get("title") or ""),
                category=category,
                engagement=thumbs,
                comments=int(item.get("comments") or 0),
                summary=body,
                tags=labels,
            )
        )
    return results


def load_signals_from_file(path: Path) -> list[DemandSignal]:
    """Load signals from local JSON array or CSV file."""
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".csv":
        reader = csv.DictReader(io.StringIO(text))
        out: list[DemandSignal] = []
        for row in reader:
            tags = [t.strip() for t in str(row.get("tags") or "").split(",") if t.strip()]
            out.append(
                DemandSignal(
                    source=str(row.get("source") or "csv"),
                    url=str(row.get("url") or ""),
                    title=str(row.get("title") or ""),
                    category=str(row.get("category") or "general"),
                    engagement=int(row.get("engagement") or 0),
                    comments=int(row.get("comments") or 0),
                    summary=str(row.get("summary") or ""),
                    tags=tags,
                )
            )
        return out

    raw = json.loads(text)
    if not isinstance(raw, list):
        raise ValueError("JSON signal file must contain a top-level list of signal objects.")
    return [
        DemandSignal(
            source=str(item.get("source") or "json"),
            url=str(item.get("url") or ""),
            title=str(item.get("title") or ""),
            category=str(item.get("category") or "general"),
            engagement=int(item.get("engagement") or 0),
            comments=int(item.get("comments") or 0),
            summary=str(item.get("summary") or ""),
            tags=list(item.get("tags") or []),
        )
        for item in raw
        if isinstance(item, dict)
    ]


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ").strip()


def render_markdown_table(items: list[ScoredOpportunity]) -> str:
    lines = [
        "# DemandRadar — Ranked Micro-App Opportunities",
        "",
        "| ID | Score | Category | Engagement | Source | Title |",
        "| ---: | ---: | --- | ---: | --- | --- |",
    ]
    for it in items:
        lines.append(
            f"| {it.id} | **{it.score}/100** | `{_md_escape(it.category)}` | {it.engagement} ({it.comments}c) | "
            f"`{_md_escape(it.source)}` | [{_md_escape(it.title)}]({it.url}) |"
        )
    return "\n".join(lines) + "\n"


def render_csv(items: list[ScoredOpportunity]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "score", "category", "source", "engagement", "comments", "title", "url", "tags"])
    for it in items:
        writer.writerow([it.id, it.score, it.category, it.source, it.engagement, it.comments, it.title, it.url, ",".join(it.tags)])
    return buf.getvalue()


def render_mvp_brief(opp: ScoredOpportunity) -> str:
    slug_base = re.sub(r"[^a-z0-9]+", "-", opp.title.lower()).strip("-")[:40] or f"tool-{opp.id}"
    return "\n".join(
        [
            f"# MVP Agent Brief — {opp.title}",
            "",
            f"- **Suggested Slug:** `{slug_base}`",
            f"- **Opportunity Score:** `{opp.score}/100` (`{json.dumps(opp.breakdown)}`)",
            f"- **Primary Signal:** {opp.url} (`{opp.engagement}` reactions · `{opp.comments}` comments)",
            f"- **Category:** `{opp.category}` | **Tags:** `{', '.join(opp.tags) or '-'}`",
            "",
            "## Problem Statement",
            "",
            opp.summary or opp.title,
            "",
            "## Recommended Two-Tier Packaging",
            "",
            "1. **Free Stage-1 MIT Open-Source Core:** Zero-dependency CLI or lightweight plugin solving the exact core pain point + offline browser demo.",
            "2. **Paid One-Time Pro Kit:** Drop-in production presets, CI/CD guardrails, batch audit reporter, and automated test suite.",
            "",
            "## Verification Checklist Before Launch",
            "",
            "- [ ] Automated pytest / unit tests verify core logic and edge cases",
            "- [ ] Zero hardcoded secrets, zero PII, MIT LICENSE bundled",
            "- [ ] Landing page copy matches exact files in the Pro ZIP",
            "",
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="demand-radar", description="Local micro-app demand pipeline & SQLite scorer.")
    ap.add_argument("--db", type=Path, default=Path("demand_radar.db"), help="SQLite database path.")
    sub = ap.add_subparsers(dest="command", required=True)

    p_imp = sub.add_parser("import", help="Import signals from a local JSON or CSV file into SQLite.")
    p_imp.add_argument("file", type=Path, help="Path to JSON or CSV signals file.")

    p_gh = sub.add_parser("fetch-github", help="Fetch high-reaction open GitHub feature issues.")
    p_gh.add_argument("query", help="GitHub issue search query (e.g. 'github actions allow-failure').")
    p_gh.add_argument("--min-reactions", type=int, default=25)
    p_gh.add_argument("--limit", type=int, default=10)
    p_gh.add_argument("--category", default="github")

    p_list = sub.add_parser("list", help="Query ranked opportunities from SQLite.")
    p_list.add_argument("--category", default=None)
    p_list.add_argument("--query", default=None)
    p_list.add_argument("--min-score", type=int, default=0)
    p_list.add_argument("--limit", type=int, default=20)
    p_list.add_argument("--format", choices=["markdown", "json", "csv"], default="markdown")

    p_brief = sub.add_parser("brief", help="Generate a coding-agent-ready MVP SPEC brief for an opportunity ID.")
    p_brief.add_argument("id", type=int, help="Opportunity ID from `demand-radar list`.")

    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = DemandStore(args.db)

    if args.command == "import":
        signals = load_signals_from_file(args.file)
        res = store.upsert_signals(signals)
        print(json.dumps(res, indent=2))
        return 0

    if args.command == "fetch-github":
        signals = fetch_github_feature_issues(
            args.query,
            min_reactions=args.min_reactions,
            limit=args.limit,
            category=args.category,
        )
        res = store.upsert_signals(signals)
        print(json.dumps({"fetched": len(signals), **res}, indent=2))
        return 0

    if args.command == "list":
        items = store.query(
            category=args.category,
            query_text=args.query,
            min_score=args.min_score,
            limit=args.limit,
        )
        if args.format == "json":
            print(json.dumps([asdict(x) for x in items], indent=2))
        elif args.format == "csv":
            print(render_csv(items), end="")
        else:
            print(render_markdown_table(items), end="")
        return 0

    if args.command == "brief":
        opp = store.get_by_id(args.id)
        if opp is None:
            print(f"Opportunity ID {args.id} not found.", file=sys.stderr)
            return 1
        print(render_mvp_brief(opp))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
