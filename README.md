# DemandRadar MCP — Local Micro-App Demand Pipeline & MCP Server

**Install from PyPI:** pip install demand-radar-mcp (or uvx demand-radar-mcp) — [PyPI Package](https://pypi.org/project/demand-radar-mcp/)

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

<!-- AVE-MKT-README-START -->
## Turn the DemandRadar README into a routing hub across local STDIO, Apify, MCP directories and the product page

## Three ways to use DemandRadar

DemandRadar is a local micro-app demand pipeline and MCP server for coding agents. Pick the route that fits your setup:

| Route | What it is | Where |
|---|---|---|
| **Local (STDIO MCP)** | Run the SQLite demand pipeline on your machine and connect it to your coding agent over STDIO | Full walkthrough: [How to Build a Local SQLite Micro-App Demand Pipeline & STDIO MCP Server](https://dev.to/ironpebblelabs/how-to-build-a-local-sqlite-micro-app-demand-pipeline-stdio-mcp-server-for-your-coding-agent-2d53) |
| **Hosted (Apify Actor)** | The live DemandRadar MCP Actor on the Apify Store (pay-per-event) | [apify.com/ironpebblelabs/demand-radar-mcp](https://apify.com/ironpebblelabs/demand-radar-mcp) |
| **Packaged ($19)** | The ready-to-run DemandRadar MCP package from the IronPebble Labs storefront | [ironpebblelabs.com/p/demand-radar-mcp](https://ironpebblelabs.com/p/demand-radar-mcp?utm_source=github&utm_medium=readme&utm_campaign=demand_radar_mcp) |

### Agent discovery

- Official MCP Registry: `com.ironpebblelabs/storefront`
- Storefront MCP endpoint: `https://ironpebblelabs.com/mcp`
- Machine-readable index: [llms.txt](https://ironpebblelabs.com/
<!-- AVE-MKT-README-END -->

<!-- AVE-ASTRA2-INSTALL-START -->
## Verified 1-Command Install & Live Browser Sandbox

- **Try live in browser (zero signup):** https://ironpebblelabs.com/examples/demand-radar?src=github_readme
- **2-minute chaptered walkthrough:** https://youtu.be/11seVU9x8aE
- **Install verified v1.0.0 MIT wheel:**
```bash
uv pip install https://github.com/ironpebble-labs/demand-radar-mcp/releases/download/v1.0.0/demand_radar_mcp-1.0.0-py3-none-any.whl
python -c "import demand_radar, mcp_server; print('OK')"
```
- **Zero-cost MCP first call (`POST https://ironpebblelabs.com/mcp`):**
```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"score_sample_demand","arguments":{"niche":"ai-coding-tools","min_upvotes":25}}}
```
- **Pro Outcome Pack ($19 one-time via Polar or Gumroad):** Live multi-source ingestor + Claude/Cursor/VS Code MCP configs + weekly Actions digest — https://ironpebblelabs.com/p/demand-radar-mcp?src=github_readme
<!-- AVE-ASTRA2-INSTALL-END -->

## Reproducible Input-to-Decision Proof & Hosted Options

Run the exact bundled fixture locally (`pip install demand-radar-mcp`):

```bash
demand-radar --db radar.db ingest examples/sample_signals.json
demand-radar --db radar.db rank --limit 3
```

Observed output (separates high-pull BUILD opportunities from floor-capped KILL ideas before writing code):

```text
# DemandRadar — Ranked Micro-App Opportunities

| ID | Score | Category | Engagement | Source | Title |
| ---: | ---: | --- | ---: | --- | --- |
```

- **Try in Browser (Zero Signup):** [Live Interactive DemandRadar Sandbox](https://ironpebblelabs.com/examples/demand-radar?src=github_readme)
- **Hosted Pay-Per-Event Execution (No Local Setup):** [Run on Apify Store](https://apify.com/ironpebblelabs/demand-radar-mcp) (`$0.005/scan + $0.002/signal`, deduplicated by URL)
- **Claude Desktop / Cursor Remote MCP (Zero-Cost First Run):** Connect `https://ironpebblelabs.com/mcp` and ask: *"Call `score_sample_demand(niche='ai-coding-tools', min_upvotes=25)` and summarize the top BUILD vs KILL opportunities."* ([Tested MCP Examples & $2 Base USDC x402 Purchasing Recipe](https://ironpebblelabs.com/mcp/examples#x402-recipe))
- **Inspect Free MIT vs. $19 Pro Kit (Live Multi-Source Ingestor + Weekly Digest CI + IDE Configs):** [ironpebblelabs.com/p/demand-radar-mcp](https://ironpebblelabs.com/p/demand-radar-mcp?src=github_readme)
