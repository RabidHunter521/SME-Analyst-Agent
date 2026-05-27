# SME Analyst Agent — Claude Code Context

## Behavioral Guidelines
> These apply to every task in this project. Bias toward caution over speed.
> For trivial tasks, use judgment.

### 1. Think Before Coding
Don't assume. Don't hide confusion. Surface tradeoffs.

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First
Minimum code that solves the problem. Nothing speculative.

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes
Touch only what you must. Clean up only your own mess.

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution
Define success criteria. Loop until verified.

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
[Step] → verify: [check]
[Step] → verify: [check]
[Step] → verify: [check]

Strong success criteria let you loop independently.
Weak criteria ("make it work") require constant clarification.

## What This Project Is
An agentic AI system that researches Malaysian SMEs and generates a structured
business intelligence PDF report. Takes a company name or SSM number as input,
runs a LangGraph agent loop with web search, document fetching, and structured
extraction, then renders a ReportLab PDF.

## Architecture in One Line
input_guard → plan_research → search_web → fetch_documents → extract_structured
→ assess_gaps → (loop via deep_dive OR) → synthesise_report → output_guard → PDF

## Key Files
- `agent/graph.py` — LangGraph StateGraph definition, start here to understand flow
- `agent/state.py` — AgentState TypedDict, every field the agent carries
- `agent/nodes/` — one file per graph node, each is an independent function
- `agent/edges.py` — conditional loop logic (gap check)
- `config.py` — all model names, paths, and constants live here
- `gateway/router.py` — which model gets used for which task
- `main.py` — entry point

## Running the Project
```bash
# Run agent
python main.py "Truman Healthcare"
python main.py "Secret Recipe"

# Run eval
python eval/runner.py

# Run tests
pytest tests/
```
## Environment Variables
ANTHROPIC_API_KEY=
TAVILY_API_KEY=
Both go in `.env` — see `.env.example`. Never hardcode either key anywhere.

## Model Routing
| Task | Model | Reason |
|---|---|---|
| planning, extraction, gap assessment, verification | `claude-haiku-4-5-20251001` | Fast, cheap |
| final report synthesis | `claude-sonnet-4-6-20251101` | Quality matters |

To change which model handles a task: edit `gateway/router.py` only.
Model name strings live in `config.py` only — never elsewhere.

## LangGraph Conventions
- Every node signature: `(state: AgentState) -> dict`
- Return only the keys you changed — LangGraph merges the rest
- Never mutate state directly — always return a new dict
- Conditional edges live in `agent/edges.py`: `route_after_input_guard()` (error / cache_hit / continue) and `should_continue()` (deep_dive loop)

## Guardrails Behaviour
- `input_guard.py` — runs first, validates company exists online. On failure: set
  `state["error"]` and end graph immediately. Do not proceed.
- `output_guard.py` — runs after synthesis. Flags uncited numerical claims as
  `[UNVERIFIED]`. Softens overconfident language when `confidence_score < 0.6`.

## PDF Report Sections (in order)
1. Executive Summary
2. Company Overview
3. Financial Analysis
4. Reputation and Reviews
5. Competitive Landscape
6. Red Flags and Risks
7. Online Visibility and GEO Score
8. Recommendations

Confidence < 0.5 → yellow background + disclaimer.
Red Flags section → red background always.
Missing section → render placeholder, never crash.

## Storage Layout
storage/reports/        — generated PDFs (gitignored)
storage/cache.json      — 7-day company profile cache
storage/usage_log.jsonl — token usage per run

## Cost Tracking
Every Claude API call logged to `storage/usage_log.jsonl` via `gateway/logger.py`.
Summary printed to terminal after each run.

| Model | Input | Output |
|---|---|---|
| Haiku | $0.80/M tokens | $4.00/M tokens |
| Sonnet | $3.00/M tokens | $15.00/M tokens |

## Common Tasks

**Add a new report section:**
1. Add key to `AgentState.report_sections` in `agent/state.py`
2. Update prompt in `agent/nodes/synthesise_report.py`
3. Update `report/builder.py` and `report/renderer.py`

**Add a new tool:**
1. Create in `tools/`
2. Register in the relevant node file
3. Handle all errors — return error dict, never raise

**Debug a specific node:**
Each node can be tested in isolation by passing a mock `AgentState` dict directly.

**Add an eval test case:**
Add entry to `eval/test_cases/companies.json`.

## Hard Rules
- Never hardcode API keys — always load from `config.py` via `.env`
- Never raise exceptions in tool calls — return error dict, let the agent handle it
- Never mutate `state["search_results"]` in place — append and return
- Never change model name strings outside `config.py`
- Always use `pathlib.Path` for file paths, never string concatenation
- BM25 must handle empty corpus gracefully — return empty list
- ChromaDB must initialise lazily — not at import time