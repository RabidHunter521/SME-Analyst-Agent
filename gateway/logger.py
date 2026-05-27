"""Logs every Claude API call to USAGE_LOG (JSONL) and prints cost summaries."""

import json
from datetime import datetime, timezone
from pathlib import Path

from config import MODEL_FAST, MODEL_SMART, USAGE_LOG

# Cost per million tokens (USD), keyed on exact model IDs from config.py.
# Add a new entry here when introducing a new model — substring matching
# silently picks the wrong rate for unusually-named models.
_COST_TABLE = {
    MODEL_FAST: {"input": 0.80, "output": 4.00},
    MODEL_SMART: {"input": 3.00, "output": 15.00},
}


def _get_rates(model: str) -> dict:
    """Look up cost rates by exact model ID. Unknown models raise."""
    if model not in _COST_TABLE:
        raise KeyError(
            f"No cost rates registered for model {model!r}. "
            f"Add it to _COST_TABLE in gateway/logger.py."
        )
    return _COST_TABLE[model]


def _compute_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    rates = _get_rates(model)
    return (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000


def log_call(
    model: str,
    task: str,
    company_name: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: float,
) -> None:
    """Compute cost and append a JSON line to USAGE_LOG."""
    cost = _compute_cost(model, input_tokens, output_tokens)
    entry = {
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "company_name": company_name,
        "task": task,
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "cost_usd": round(cost, 6),
        "latency_ms": round(latency_ms, 2),
    }

    log_path = Path(USAGE_LOG)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def print_summary(company_name: str) -> None:
    """Read USAGE_LOG and print a cost/token summary for the given company."""
    log_path = Path(USAGE_LOG)
    if not log_path.exists():
        print(f"[usage] No log file found at {log_path}")
        return

    entries = []
    try:
        for line in log_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("company_name") == company_name:
                entries.append(entry)
    except OSError:
        print(f"[usage] Could not read log file at {log_path}")
        return

    if not entries:
        print(f"[usage] No log entries for '{company_name}'")
        return

    total_input = sum(e.get("input_tokens", 0) for e in entries)
    total_output = sum(e.get("output_tokens", 0) for e in entries)
    total_tokens = sum(e.get("total_tokens", 0) for e in entries)
    total_cost = sum(e.get("cost_usd", 0.0) for e in entries)
    latencies = [e["latency_ms"] for e in entries if "latency_ms" in e]
    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

    # Model breakdown
    model_counts: dict = {}
    for e in entries:
        m = e.get("model", "unknown")
        model_counts[m] = model_counts.get(m, 0) + 1

    print(f"\n{'=' * 50}")
    print(f"  Usage Summary — {company_name}")
    print(f"{'=' * 50}")
    print(f"  Calls         : {len(entries)}")
    print(f"  Input tokens  : {total_input:,}")
    print(f"  Output tokens : {total_output:,}")
    print(f"  Total tokens  : {total_tokens:,}")
    print(f"  Total cost    : ${total_cost:.4f}")
    print(f"  Avg latency   : {avg_latency:.1f} ms")
    print(f"  Models used:")
    for model, count in sorted(model_counts.items()):
        print(f"    {model}: {count} call{'s' if count != 1 else ''}")
    print(f"{'=' * 50}\n")
