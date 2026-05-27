"""Generate 10 focused research questions for the target company."""

import time

from langchain_core.messages import HumanMessage

from agent.state import AgentState
from gateway.logger import log_call
from gateway.router import get_model


async def plan_research(state: AgentState) -> dict:
    """Generate 10 focused research questions for this company."""
    company_name = state["company_name"]

    prompt = (
        f"You are a business intelligence researcher. Generate exactly 10 specific, "
        f"focused research questions to investigate the Malaysian company '{company_name}'.\n\n"
        f"Cover these areas: financials, reputation, competitors, risks, and online presence. "
        f"Format your response as a numbered list (1. ... 2. ... etc). "
        f"Each question should be specific and actionable for web research."
    )

    model = get_model("planning")
    start = time.monotonic()
    try:
        response = await model.ainvoke([HumanMessage(content=prompt)])
        latency_ms = (time.monotonic() - start) * 1000

        usage = getattr(response, "usage_metadata", None) or {}
        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        log_call(
            model=model.model,
            task="planning",
            company_name=company_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
        )

        text = response.content
        questions = _parse_numbered_list(text)

        # Pad to 10 if parsing yielded fewer
        while len(questions) < 10:
            questions.append(f"Research {company_name} business operations")

        return {"research_plan": questions[:10]}

    except Exception:
        return {"research_plan": [f"Research {company_name} company overview"]}


def _parse_numbered_list(text: str) -> list[str]:
    """Extract items from a numbered list in LLM output."""
    lines = text.strip().splitlines()
    questions = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Match lines starting with a number followed by . or )
        for sep in (". ", ") ", ".\t", ")\t"):
            if line[0].isdigit() and sep in line:
                _, _, rest = line.partition(sep)
                rest = rest.strip()
                if rest:
                    questions.append(rest)
                break
    return questions
