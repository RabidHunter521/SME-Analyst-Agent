"""Input guard — first node in the graph. Validates company exists and resolves name."""

import re

from agent.state import AgentState
from tools.web_search import search

# SSM number patterns
_SSM_PURE_DIGITS = re.compile(r'^\d{6,12}$')
_SSM_BRN_FORMAT = re.compile(r'^\d{6,12}-[A-Z]$')


def _is_ssm_number(value: str) -> bool:
    return bool(_SSM_PURE_DIGITS.match(value) or _SSM_BRN_FORMAT.match(value))


async def input_guard(state: AgentState) -> dict:
    """
    Validate company input. On failure: return {"error": "message"}.
    On success: return {"company_name": str, "ssm_number": str|None, "error": None}
    """
    company_input = (state.get("company_input") or "").strip()

    if not company_input:
        return {"error": "Company input is empty. Please provide a company name or SSM number."}

    # Detect if input looks like an SSM number
    ssm_number: str | None = company_input if _is_ssm_number(company_input) else None

    # Quick web search to confirm the company exists online
    query = f"{company_input} company Malaysia"
    results = await search(query, max_results=5)

    if not results:
        return {"error": f"Company not found: {company_input}"}

    # Resolve company name from first result title when input was an SSM number,
    # otherwise trust the user-supplied name.
    if ssm_number:
        first_title = results[0].get("title", "").strip()
        company_name = first_title if first_title else company_input
    else:
        company_name = company_input

    return {
        "company_name": company_name,
        "ssm_number": ssm_number,
        "error": None,
    }
