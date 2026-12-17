"""Automated unit and STDIO MCP integration tests for DemandRadar MCP."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import demand_radar as dr  # noqa: E402

SAMPLE = ROOT / "examples" / "sample_signals.json"


def test_import_dedup_and_deterministic_scoring(tmp_path: Path) -> None:
    db_path = tmp_path / "radar.db"
    store = dr.DemandStore(db_path)
    signals = dr.load_signals_from_file(SAMPLE)
    assert len(signals) == 5

    r1 = store.upsert_signals(signals)
    assert r1 == {"inserted": 5, "updated": 0}
    # Second import deduplicates cleanly by canonical URL
    r2 = store.upsert_signals(signals)
    assert r2 == {"inserted": 0, "updated": 5}

    ranked = store.query(min_score=0, limit=10)
    assert len(ranked) == 5
    # High-signal DevOps tools must outscore the two-sided dating/marketplace trap by wide margin
    assert ranked[0].score >= 80
    assert ranked[-1].category == "consumer"
    assert ranked[-1].score < 45


def test_exports_and_mvp_brief(tmp_path: Path) -> None:
    db_path = tmp_path / "radar.db"
    store = dr.DemandStore(db_path)
    store.upsert_signals(dr.load_signals_from_file(SAMPLE))

    ranked = store.query(category="devops")
    assert len(ranked) == 2
    md = dr.render_markdown_table(ranked)
    assert "DemandRadar" in md
    csv_out = dr.render_csv(ranked)
    assert "id,score,category,source" in csv_out
    brief = dr.render_mvp_brief(ranked[0])
    assert "# MVP Agent Brief" in brief
    assert "Opportunity Score" in brief


def test_mcp_server_stdio_jsonrpc_end_to_end(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp.db"
    store = dr.DemandStore(db_path)
    store.upsert_signals(dr.load_signals_from_file(SAMPLE))

    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search_opportunities", "arguments": {"min_score": 70}}},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "score_idea",
                "arguments": {
                    "title": "CLI validator for GitHub Actions matrix YAML",
                    "engagement": 500,
                    "comments": 40,
                    "tags": ["github actions", "cli", "yaml"],
                },
            },
        },
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "generate_mvp_brief", "arguments": {"id": 1}}},
    ]
    stdin_payload = "\n".join(json.dumps(m) for m in messages) + "\n"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "mcp_server.py"), "--db", str(db_path)],
        input=stdin_payload,
        capture_output=True,
        text=True,
        check=True,
    )
    responses = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
    assert len(responses) == 5  # notification produces no response
    assert responses[0]["result"]["serverInfo"]["name"] == "demand-radar-mcp"
    tool_names = [t["name"] for t in responses[1]["result"]["tools"]]
    assert tool_names == ["search_opportunities", "score_idea", "ingest_github_issues", "generate_mvp_brief"]

    search_data = json.loads(responses[2]["result"]["content"][0]["text"])
    assert search_data["count"] >= 3
    score_data = json.loads(responses[3]["result"]["content"][0]["text"])
    assert score_data["score"] >= 80
    assert "# MVP Agent Brief" in responses[4]["result"]["content"][0]["text"]
