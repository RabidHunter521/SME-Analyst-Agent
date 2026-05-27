"""Synthesise all research into a structured report. Uses MODEL_SMART."""

import asyncio
import re
import time

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from agent.state import AgentState
from gateway.logger import log_call
from gateway.retry import async_with_retry
from gateway.router import get_model
from gateway.usage_callback import TokenUsageCallback

_SECTIONS = [
    "executive_summary",
    "company_overview",
    "financial_analysis",
    "reputation_and_reviews",
    "competitive_landscape",
    "red_flags_and_risks",
    "online_visibility",
    "recommendations",
]

_SECTION_PROMPTS = {
    "executive_summary": (
        "Write a concise executive summary (3-5 sentences) for {company_name}. "
        "Highlight key findings, overall assessment, and top recommendation."
    ),
    "company_overview": (
        "Write a company overview for {company_name} covering: founding year, "
        "headquarters, industry, key products/services, employee count, and leadership."
    ),
    "financial_analysis": (
        "Analyse the financial position of {company_name}. Cover revenue, "
        "profitability, growth trends, funding, and any financial risks. "
        "Note where data is unavailable."
    ),
    "reputation_and_reviews": (
        "Summarise the reputation of {company_name} based on news, reviews, "
        "social media, and public perception. Include both positive and negative signals."
    ),
    "competitive_landscape": (
        "Describe the competitive landscape for {company_name}. Who are the main "
        "competitors? What is the company's positioning and competitive advantages?"
    ),
    "red_flags_and_risks": (
        "List all red flags and risks identified for {company_name}. Include "
        "operational, financial, legal, reputational, and market risks. "
        "Be specific and cite evidence where possible."
    ),
    "online_visibility": (
        "Assess the online visibility of {company_name}. Cover website quality, "
        "social media presence, search rankings, and overall digital footprint."
    ),
    "recommendations": (
        "Provide 3-5 specific, actionable recommendations for stakeholders "
        "engaging with {company_name}. Ground each recommendation in the evidence gathered."
    ),
}


class Claim(BaseModel):
    marker: int = Field(description="Local citation marker number, 1-indexed, matching [N] tokens in text")
    source_url: str = Field(description="Exact URL of the source from RESEARCH CONTEXT")
    quote: str = Field(description="Short paraphrase of the cited claim")


class SectionOutput(BaseModel):
    text: str = Field(
        description=(
            "Section narrative. Every factual claim about the company that comes "
            "from RESEARCH CONTEXT must be followed by an inline marker like [1] or [2]. "
            "Markers are 1-indexed, local to this section."
        )
    )
    claims: list[Claim] = Field(
        default_factory=list,
        description="One entry per unique marker used in text. Each must reference a real URL from RESEARCH CONTEXT.",
    )


def _build_context(state: AgentState) -> str:
    """Build a context block from extracted data and top search results."""
    extracted = state.get("extracted_data", {})
    search_results = state.get("search_results", [])

    parts = []

    if extracted:
        parts.append("=== EXTRACTED COMPANY DATA ===")
        for k, v in extracted.items():
            if v:
                parts.append(f"{k}: {v}")

    if search_results:
        parts.append("\n=== RESEARCH SOURCES (top 15) ===")
        for result in search_results[:15]:
            title = result.get("title", "")
            url = result.get("url", "")
            content = result.get("full_content") or result.get("content", "")
            snippet = content[:600] if content else ""
            parts.append(f"\n[{title}] {url}\n{snippet}")

    return "\n".join(parts)


def _error_message_for(exc: Exception) -> str:
    err_str = str(exc).lower()
    if "credit" in err_str or "balance" in err_str or "billing" in err_str:
        return (
            "Data unavailable — Anthropic API credits exhausted. "
            "Please top up your account at console.anthropic.com/billing and re-run."
        )
    if "401" in err_str or "authentication" in err_str or "api_key" in err_str:
        return "Data unavailable — invalid Anthropic API key. Check your .env file."
    if "rate" in err_str or "429" in err_str:
        return "Data unavailable — API rate limit reached. Please wait and re-run."
    return "Data unavailable — section could not be generated. Check logs for details."


async def _generate_section(
    section: str,
    company_name: str,
    system_message: SystemMessage,
    structured_model,
) -> tuple[str, SectionOutput | None, dict]:
    """Generate a single report section. Returns (section_name, output, usage)."""
    section_label = section.replace("_", " ").title()
    prompt_template = _SECTION_PROMPTS[section]
    section_prompt = prompt_template.format(company_name=company_name)

    user_prompt = (
        f"=== YOUR TASK ===\n{section_prompt}\n\n"
        f"Write the '{section_label}' section. Inline a citation marker like [1] [2] "
        f"after every factual claim that comes from RESEARCH CONTEXT. Number markers "
        f"locally starting at 1. In the `claims` list, give one entry per unique marker "
        f"with the exact source_url from RESEARCH CONTEXT. If a sentence is general "
        f"knowledge or contains no specific claim, no marker is needed."
    )

    usage = TokenUsageCallback()
    start = time.monotonic()
    try:
        output: SectionOutput = await async_with_retry(
            lambda: structured_model.ainvoke(
                [system_message, HumanMessage(content=user_prompt)],
                config={"callbacks": [usage]},
            )
        )
        latency_ms = (time.monotonic() - start) * 1000
        return section, output, {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        latency_ms = (time.monotonic() - start) * 1000
        fallback = SectionOutput(text=_error_message_for(exc), claims=[])
        return section, fallback, {
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "latency_ms": latency_ms,
        }


_MARKER_RE = re.compile(r"\[(\d+)\]")


def _remap_markers(section_output: SectionOutput, url_to_global: dict[str, int],
                   next_global_id: list[int]) -> tuple[str, dict[int, int]]:
    """Replace local [N] markers in section text with global [M] markers.

    Returns the rewritten text and the local→global mapping actually used.
    Unknown markers (no matching claim) are left in place so output_guard can flag them.
    """
    local_to_global: dict[int, int] = {}
    by_marker: dict[int, Claim] = {c.marker: c for c in section_output.claims}

    def _replace(match: re.Match) -> str:
        local_id = int(match.group(1))
        claim = by_marker.get(local_id)
        if not claim or not claim.source_url:
            return match.group(0)
        url = claim.source_url.strip()
        global_id = url_to_global.get(url)
        if global_id is None:
            global_id = next_global_id[0]
            url_to_global[url] = global_id
            next_global_id[0] += 1
        local_to_global[local_id] = global_id
        return f"[{global_id}]"

    rewritten = _MARKER_RE.sub(_replace, section_output.text)
    return rewritten, local_to_global


async def synthesise_report(state: AgentState) -> dict:
    """Synthesise all research into a structured report."""
    company_name = state["company_name"]
    search_results = state.get("search_results", [])

    model = get_model("synthesis")
    structured_model = model.with_structured_output(SectionOutput)
    context = _build_context(state)

    # Shared context goes in a SystemMessage with cache_control. The first of
    # the 8 concurrent calls writes the cache; the rest read it (90% discount).
    system_message = SystemMessage(content=[
        {
            "type": "text",
            "text": (
                f"You are a senior business analyst writing a report on '{company_name}'.\n\n"
                f"=== RESEARCH CONTEXT ===\n{context}"
            ),
            "cache_control": {"type": "ephemeral"},
        }
    ])

    tasks = [
        _generate_section(section, company_name, system_message, structured_model)
        for section in _SECTIONS
    ]

    # Stream progress as each section completes — a full synthesis takes minutes
    # and the user previously had no visibility into per-section progress.
    total = len(tasks)
    print(f"[synthesis] generating {total} sections for {company_name}...")
    results_by_section: dict[str, tuple] = {}
    for completed_idx, coro in enumerate(asyncio.as_completed(tasks), start=1):
        section, output, usage = await coro
        label = section.replace("_", " ").title()
        latency_s = usage["latency_ms"] / 1000
        print(f"[synthesis] ({completed_idx}/{total}) {label} — {latency_s:.1f}s")
        results_by_section[section] = (section, output, usage)

    # Preserve original section order for downstream consumers (renderer, citations).
    results = [results_by_section[s] for s in _SECTIONS]

    # Build global citation list from claims across all sections, deduped by URL.
    # Title/quote come from the first claim that introduces each URL; fall back
    # to matching against the original search_results when a title is available.
    title_by_url = {r.get("url", ""): r.get("title", "") for r in search_results if r.get("url")}

    url_to_global: dict[str, int] = {}
    next_global_id = [1]
    citation_by_id: dict[int, dict] = {}

    report_sections: dict[str, str] = {}
    total_input = 0
    total_output = 0
    total_latency = 0.0

    for section, output, usage in results:
        rewritten_text, _local_map = _remap_markers(output, url_to_global, next_global_id)
        report_sections[section] = rewritten_text

        # Register quote/title for newly-seen URLs
        for claim in output.claims:
            url = (claim.source_url or "").strip()
            if not url:
                continue
            global_id = url_to_global.get(url)
            if global_id is None or global_id in citation_by_id:
                continue
            citation_by_id[global_id] = {
                "id": global_id,
                "title": title_by_url.get(url, ""),
                "url": url,
                "quote": claim.quote,
            }

        total_input += usage["input_tokens"]
        total_output += usage["output_tokens"]
        total_latency += usage["latency_ms"]

    log_call(
        model=model.model,
        task="synthesis",
        company_name=company_name,
        input_tokens=total_input,
        output_tokens=total_output,
        latency_ms=total_latency,
    )

    citations = [citation_by_id[i] for i in sorted(citation_by_id)]

    return {
        "report_sections": report_sections,
        "citations": citations,
    }
