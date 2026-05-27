# SME Analyst Agent

An agentic AI system that researches Malaysian SMEs and generates structured business intelligence PDF reports. Given a company name or SSM registration number, the agent runs a LangGraph pipeline that searches the web, fetches documents, extracts structured data, assesses information gaps, and synthesises a professional PDF report covering financials, reputation, competitive landscape, red flags, and actionable recommendations.

---

## Requirements

- **Python** 3.11 or higher
- **API keys:**
  - `ANTHROPIC_API_KEY` — Claude (Haiku + Sonnet) for reasoning and synthesis
  - `TAVILY_API_KEY` — web search
- **Optional:** `LANGSMITH_API_KEY` for tracing (agent still runs without it)

---

## Installation

```bash
pip install -r requirements.txt
```

---

## Configuration

Copy the example env file and fill in your API keys:

```bash
cp .env.example .env
```

Open `.env` and set:

```
ANTHROPIC_API_KEY=sk-ant-...
TAVILY_API_KEY=tvly-...

# Optional LangSmith tracing
LANGSMITH_API_KEY=ls__...
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=sme-analyst-agent
```

---

## Usage

```bash
# By positional argument
python main.py "Truman Healthcare"
python main.py "Secret Recipe"

# By flag
python main.py --company "Petronas"
python main.py -c "Grab Holdings"

# By SSM number
python main.py 123456-X
```

The report PDF is saved to `storage/reports/` and the path is printed on completion.

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Running Eval

```bash
python eval/runner.py
```

Test cases are defined in `eval/test_cases/companies.json`.

---

## Project Structure

```
sme-analyst-agent/
├── main.py                      # CLI entry point
├── config.py                    # Model names, paths, env constants
├── requirements.txt
├── .env.example
│
├── agent/
│   ├── graph.py                 # LangGraph StateGraph definition
│   ├── state.py                 # AgentState TypedDict (15 fields)
│   ├── edges.py                 # Conditional loop logic
│   └── nodes/
│       ├── plan_research.py
│       ├── search_web.py
│       ├── fetch_documents.py
│       ├── extract_structured.py
│       ├── assess_gaps.py
│       ├── deep_dive.py
│       └── synthesise_report.py
│
├── gateway/
│   ├── router.py                # Model selection per task
│   ├── cache.py                 # 7-day JSON company profile cache
│   ├── logger.py                # Token usage + cost logging
│   └── observability.py        # LangSmith tracing setup
│
├── guardrails/
│   ├── input_guard.py           # Validates company exists online
│   └── output_guard.py         # Flags unverified claims, softens overconfidence
│
├── report/
│   ├── builder.py               # Assembles report sections into a data structure
│   └── renderer.py             # ReportLab PDF renderer
│
├── tools/                       # Agent tool wrappers (web, fetch, etc.)
│
├── eval/
│   ├── runner.py
│   └── test_cases/
│       └── companies.json
│
├── tests/                       # pytest test suite
│
└── storage/
    ├── reports/                 # Generated PDF reports (gitignored)
    ├── cache.json               # Company profile cache
    └── usage_log.jsonl          # Per-run token and cost log
```

---

## Architecture

The agent runs an 8-step pipeline:

```
input_guard
    → plan_research
    → search_web
    → fetch_documents
    → extract_structured
    → assess_gaps
    → deep_dive (loops back to extract_structured if gaps remain, max 3 iterations)
    → synthesise_report
    → output_guard
    → report_builder (PDF)
```

1. **input_guard** — Validates that the company exists online. Exits early with an error if not found.
2. **plan_research** — Generates a list of targeted research questions for the company.
3. **search_web** — Runs Tavily searches for each research question.
4. **fetch_documents** — Fetches and parses full document content from search result URLs.
5. **extract_structured** — Uses Claude Haiku to extract structured data (financials, directors, reviews, etc.).
6. **assess_gaps** — Identifies missing information and decides whether to loop or proceed.
7. **deep_dive** — Runs additional targeted searches to fill gaps (up to 3 iterations).
8. **synthesise_report** — Uses Claude Sonnet to write all 8 report sections with citations.
9. **output_guard** — Flags uncited numerical claims as `[UNVERIFIED]`; softens language when confidence < 0.6.
10. **report_builder** — Renders the final PDF via ReportLab.

---

## Report Sections

1. Executive Summary
2. Company Overview
3. Financial Analysis
4. Reputation and Reviews
5. Competitive Landscape
6. Red Flags and Risks
7. Online Visibility and GEO Score
8. Recommendations

Sections with confidence < 0.5 are rendered with a yellow background and a disclaimer. The Red Flags section always uses a red background. Missing sections render as placeholders — the report never crashes.

---

## Cost Estimates

Costs are logged to `storage/usage_log.jsonl` and printed after each run.

| Model | Input | Output | Typical use |
|---|---|---|---|
| Claude Haiku | $0.80 / M tokens | $4.00 / M tokens | Planning, extraction, gap assessment |
| Claude Sonnet | $3.00 / M tokens | $15.00 / M tokens | Final report synthesis |

A typical run costs **$0.05 – $0.20 USD** depending on company data availability and number of deep-dive loops.

---

## Caching

Company profiles are cached for 7 days in `storage/cache.json`. Re-running the same company within the TTL skips research and generates the report from the cached data. Delete the cache entry or wait for TTL expiry to force a fresh run.
