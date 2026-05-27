"""Extract structured company profile from search results using Pydantic."""

import time
from typing import Optional

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from agent.state import AgentState
from gateway.logger import log_call
from gateway.retry import async_with_retry
from gateway.router import get_model
from gateway.usage_callback import TokenUsageCallback


class CompanyProfile(BaseModel):
    company_name: str = Field(description="Official company name")
    registration_number: Optional[str] = Field(None, description="SSM/BRN registration number")
    industry: Optional[str] = Field(None, description="Primary industry or sector")
    founded_year: Optional[int] = Field(None, description="Year company was founded")
    headquarters: Optional[str] = Field(None, description="HQ location")
    employee_count: Optional[str] = Field(None, description="Number of employees")
    annual_revenue: Optional[str] = Field(None, description="Annual revenue if available")
    key_products_services: list[str] = Field(default_factory=list, description="Main products or services")
    key_executives: list[str] = Field(default_factory=list, description="Names of key executives")
    recent_news: list[str] = Field(default_factory=list, description="Recent news headlines")
    red_flags: list[str] = Field(default_factory=list, description="Potential risks or concerns")
    online_presence: Optional[str] = Field(None, description="Website and social media presence")


async def extract_structured(state: AgentState) -> dict:
    """Extract structured company profile from search results."""
    company_name = state["company_name"]
    search_results = state.get("search_results", [])

    # Prioritise PDFs (annual reports etc. — highest signal density), then newest
    # gap-fill results, then Tavily relevance. Previous order pushed PDF content
    # past the window and starved extraction of the richest source.
    def _is_pdf(r: dict) -> int:
        return 1 if r.get("url", "").lower().endswith(".pdf") else 0

    ranked = sorted(
        search_results,
        key=lambda r: (_is_pdf(r), r.get("loop_iteration", 0), r.get("score", 0.0)),
        reverse=True,
    )

    # PDFs get a much larger window than HTML snippets so annual report content
    # actually reaches the model. Haiku's 200K context easily absorbs this.
    PDF_CHAR_BUDGET = 8000
    HTML_CHAR_BUDGET = 1500
    MAX_RESULTS = 12

    content_snippets = []
    for result in ranked[:MAX_RESULTS]:
        title = result.get("title", "")
        url = result.get("url", "")
        content = result.get("full_content") or result.get("content", "")
        budget = PDF_CHAR_BUDGET if _is_pdf(result) else HTML_CHAR_BUDGET
        snippet = content[:budget] if content else ""
        content_snippets.append(f"[{title}] ({url})\n{snippet}")

    content = "\n\n---\n\n".join(content_snippets)

    prompt = (
        f"Extract a structured company profile for '{company_name}' from these sources:\n\n"
        f"{content}"
    )

    model = get_model("extraction")
    structured_model = model.with_structured_output(CompanyProfile)
    usage = TokenUsageCallback()

    start = time.monotonic()
    try:
        profile: CompanyProfile = await async_with_retry(
            lambda: structured_model.ainvoke(
                [HumanMessage(content=prompt)],
                config={"callbacks": [usage]},
            )
        )
        latency_ms = (time.monotonic() - start) * 1000

        log_call(
            model=model.model,
            task="extraction",
            company_name=company_name,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            latency_ms=latency_ms,
        )

        return {"extracted_data": profile.model_dump()}

    except Exception:
        return {"extracted_data": {"company_name": company_name}}
