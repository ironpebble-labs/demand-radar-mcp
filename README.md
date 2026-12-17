# DemandRadar MCP — Local Micro-App Demand Pipeline & MCP Server

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3b82f6.svg)](pyproject.toml)
[![MCP STDIO](https://img.shields.io/badge/MCP-STDIO%20JSON--RPC%202.0-10b981.svg)](mcp_server.py)

**Turn public developer pain signals (GitHub Issues, Hacker News, WordPress, local JSON/CSV) into a ranked local SQLite opportunity database — and expose it directly to Claude Code, Cursor, Windsurf, or Antigravity via a zero-dependency STDIO MCP server.**

Built by [IronPebble Labs](https://ironpebblelabs.com/p/demand-radar-mcp). Zero external Python packages. No paid SaaS lock-in, no email-gated spreadsheets, no synchronous cohorts.

---

## Quick Start

```bash
# 1. Import sample developer pain signals into local SQLite
python3 demand_radar.py --db demand_radar.db import examples/sample_signals.json

# 2. View ranked micro-app opportunities (Markdown, JSON, or CSV)
python3 demand_radar.py --db demand_radar.db list --min-score 60 --format markdown

# 3. Fetch live high-reaction open GitHub feature requests
python3 demand_radar.py --db demand_radar.db fetch-github "terraform exclude" --min-reactions 50

# 4. Generate a coding-agent MVP SPEC brief for opportunity #1
python3 demand_radar.py --db demand_radar.db brief 1

# 5. Start the STDIO MCP Server for your AI coding agent
python3 mcp_server.py --db demand_radar.db
```

## MCP Tools Exposed (`mcp_server.py`)
- `search_opportunities` — Query and rank local SQLite opportunities by category, keyword, and minimum score.
- `score_idea` — Run the deterministic 0–100 rubric (engagement, problem clarity, organic distribution, solo scope fit).
- `ingest_github_issues` — Pull live high-vote GitHub issues into SQLite on demand.
- `generate_mvp_brief` — Output a structured `SPEC.md` brief ready for a coding agent to build.

## Pro Multi-Source Collector & Agent Kit ($19 One-Time)
Want 6-source automated ingestion (GitHub, Hacker News, WordPress.org, PyPI, npm, Bluesky), 5 ready-to-run YAML niche packs, a branded HTML/Markdown Spec & Gap Compiler, drop-in MCP configs for Claude/Cursor/Windsurf/VS Code, and a weekly GitHub Actions digest workflow?

👉 **[Get DemandRadar MCP Pro ($19 one-time)](https://ironpebblelabs.com/p/demand-radar-mcp)**

## License
MIT License — see [`LICENSE`](LICENSE). Support: `support@ironpebblelabs.com`.
