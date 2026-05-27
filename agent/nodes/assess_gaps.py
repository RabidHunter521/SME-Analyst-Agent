"""Identify what important information is still missing from extracted data."""

import time

from langchain_core.messages import HumanMessage

from agent.state import AgentState
from gateway.logger import log_call
from gateway.router import get_model

_REQUIRED_FIELDS = ("industry", "key_executives", "founded_year", "annual_revenue", "red_flags")


async def assess_gaps(state: AgentState) -> dict:
    """Identify what important information is still missing."""
    company_name = state["company_name"]
    extracted_data = state.get("extracted_data", {})
    loop_count = state.get("loop_count", 0)

    # Build a summary of what we have vs. what's missing
    missing_fields = []
    for field in _REQUIRED_FIELDS:
        value = extracted_data.get(field)
        if not value or (isinstance(value, list) and len(value) == 0):
            missing_fields.append(field)

    extracted_summary = "\n".join(
        f"- {k}: {v}" for k, v in extracted_data.items() if v
    )

    prompt = (
        f"You are reviewing research on the Malaysian company '{company_name}'.\n\n"
        f"Current extracted data:\n{extracted_summary or '(none yet)'}\n\n"
        f"Fields still missing or empty: {', '.join(missing_fields) or 'none'}\n\n"
        f"List up to 5 critical pieces of information that are still missing and "
        f"would be valuable for a business intelligence report. "
        f"Format as a simple numbered list (1. ... 2. ...). "
        f"If all critical information is present, respond with: 'No gaps found.'"
    )

    model = get_model("gap_assessment")
    start = time.monotonic()
    try:
        response = await model.ainvoke([HumanMessage(content=prompt)])
        latency_ms = (time.monotonic() - start) * 1000

        usage = getattr(response, "usage_metadata", None) or {}
        log_call(
            model=model.model,
            task="gap_assessment",
            company_name=company_name,
            input_tokens=usage.get("input_tokens", 0),
            output_tokens=usage.get("output_tokens", 0),
            latency_ms=latency_ms,
        )

        text = response.content.strip()
        if "no gaps found" in text.lower():
            gaps = []
        else:
            gaps = _parse_numbered_list(text)[:5]

        return {"gaps": gaps, "loop_count": loop_count + 1}

    except Exception:
        return {"gaps": [], "loop_count": loop_count + 1}


def _parse_numbered_list(text: str) -> list[str]:
    """Extract items from a numbered list in LLM output."""
    lines = text.strip().splitlines()
    items = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        for sep in (". ", ") ", ".\t", ")\t"):
            if line[0].isdigit() and sep in line:
                _, _, rest = line.partition(sep)
                rest = rest.strip()
                if rest:
                    items.append(rest)
                break
    return items
