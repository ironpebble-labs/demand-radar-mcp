#!/usr/bin/env python3
"""DemandRadar MCP Server — Zero-dependency STDIO JSON-RPC 2.0 MCP server for coding agents.

Connect from Claude Code, Cursor, Windsurf, Antigravity, or VS Code MCP to search local
SQLite demand signals, deterministically score new micro-app ideas, ingest GitHub Issues,
and generate coding-agent MVP specs. Zero third-party Python dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from demand_radar import (
    DemandSignal,
    DemandStore,
    fetch_github_feature_issues,
    render_mvp_brief,
    score_signal,
)

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "search_opportunities",
        "description": "Search and rank stored micro-app demand opportunities in local SQLite by category, keyword, and minimum score (0-100).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "Optional category filter (e.g. devops, wordpress, cli)."},
                "query": {"type": "string", "description": "Optional keyword search across title, summary, and tags."},
                "min_score": {"type": "integer", "description": "Minimum 0-100 opportunity score.", "default": 0},
                "limit": {"type": "integer", "description": "Maximum rows to return (1-100).", "default": 15},
            },
        },
    },
    {
        "name": "score_idea",
        "description": "Run the deterministic 0-100 micro-app feasibility rubric on a candidate pain point without calling an LLM.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Concise title of the problem or micro-tool idea."},
                "summary": {"type": "string", "description": "Short description of the workflow gap or target buyer."},
                "engagement": {"type": "integer", "description": "Observed upvotes/reactions count.", "default": 0},
                "comments": {"type": "integer", "description": "Observed developer comment count.", "default": 0},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Ecosystem keywords (e.g. ['github actions', 'cli']).",
                },
            },
            "required": ["title"],
        },
    },
    {
        "name": "ingest_github_issues",
        "description": "Fetch live high-reaction open GitHub feature requests for a query and upsert them into local SQLite.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "GitHub search query (e.g. 'terraform exclude')."},
                "min_reactions": {"type": "integer", "default": 25},
                "limit": {"type": "integer", "default": 10},
                "category": {"type": "string", "default": "github"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "generate_mvp_brief",
        "description": "Generate a structured SPEC.md coding-agent brief for an opportunity ID stored in SQLite.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "Opportunity ID returned by search_opportunities."},
            },
            "required": ["id"],
        },
    },
]


def handle_rpc_request(req: dict[str, Any], store: DemandStore) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return the response dict (or None for notifications)."""
    method = str(req.get("method") or "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    def _ok(result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _err(code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        client_ver = str(params.get("protocolVersion") or MCP_PROTOCOL_VERSION)
        return _ok(
            {
                "protocolVersion": client_ver,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "demand-radar-mcp", "version": "1.0.0"},
            }
        )

    if method == "ping":
        return _ok({})

    if method == "tools/list":
        return _ok({"tools": TOOLS})

    if method == "tools/call":
        name = str(params.get("name") or "")
        args = params.get("arguments") or {}

        def _tool_json(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
            res: dict[str, Any] = {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}
            if is_error:
                res["isError"] = True
            return _ok(res)

        if name == "search_opportunities":
            rows = store.query(
                category=args.get("category"),
                query_text=args.get("query"),
                min_score=int(args.get("min_score") or 0),
                limit=int(args.get("limit") or 15),
            )
            return _tool_json({"count": len(rows), "opportunities": [asdict(r) for r in rows]})

        if name == "score_idea":
            title = str(args.get("title") or "").strip()
            if not title:
                return _tool_json({"error": "title is required"}, is_error=True)
            sig = DemandSignal(
                source="mcp",
                url="https://example.invalid/idea",
                title=title,
                summary=str(args.get("summary") or ""),
                engagement=int(args.get("engagement") or 0),
                comments=int(args.get("comments") or 0),
                tags=list(args.get("tags") or []),
            )
            score, breakdown = score_signal(sig)
            return _tool_json({"title": title, "score": score, "breakdown": breakdown})

        if name == "ingest_github_issues":
            q = str(args.get("query") or "").strip()
            if not q:
                return _tool_json({"error": "query is required"}, is_error=True)
            try:
                sigs = fetch_github_feature_issues(
                    q,
                    min_reactions=int(args.get("min_reactions") or 25),
                    limit=int(args.get("limit") or 10),
                    category=str(args.get("category") or "github"),
                    github_token=os.environ.get("GITHUB_TOKEN") or None,
                )
                counts = store.upsert_signals(sigs)
                return _tool_json({"fetched": len(sigs), **counts})
            except Exception as exc:
                return _tool_json({"error": f"GitHub fetch failed: {exc}"}, is_error=True)

        if name == "generate_mvp_brief":
            opp_id = int(args.get("id") or 0)
            opp = store.get_by_id(opp_id)
            if opp is None:
                return _tool_json({"error": f"Opportunity id {opp_id} not found"}, is_error=True)
            return _ok({"content": [{"type": "text", "text": render_mvp_brief(opp)}]})

        return _err(-32601, f"Unknown tool: {name}")

    return _err(-32601, f"Method not found: {method}")


def serve_stdio(db_path: Path) -> int:
    """Serve newline-delimited JSON-RPC 2.0 messages over stdin/stdout."""
    store = DemandStore(db_path)
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc_request(req, store)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="demand-radar-mcp", description="STDIO JSON-RPC 2.0 MCP server for DemandRadar.")
    ap.add_argument("--db", type=Path, default=Path(os.environ.get("DEMAND_RADAR_DB", "demand_radar.db")))
    args = ap.parse_args(argv)
    return serve_stdio(args.db)


if __name__ == "__main__":
    sys.exit(main())
