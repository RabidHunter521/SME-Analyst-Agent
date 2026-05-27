"""LangGraph state container for the SME Analyst Agent.

AgentState is the single TypedDict that flows through every node in the graph.
Each node receives the full state and returns only the keys it modifies.
"""

from __future__ import annotations

from typing import Optional, TypedDict


class AgentState(TypedDict):
    company_input: str            # raw user input (company name or SSM number)
    company_name: str             # resolved company name
    ssm_number: Optional[str]     # SSM registration number if known
    research_plan: list[str]      # list of research questions
    search_results: list[dict]    # raw search results from Tavily
    extracted_data: dict          # structured data extracted from search results
    gaps: list[str]               # identified information gaps
    loop_count: int               # current deep-dive iteration count
    cache_hit: bool               # True when extracted_data was loaded from cache
    report_sections: dict         # final report sections keyed by section name
    citations: list[dict]         # global citation list: [{id, title, url, quote}]
    output_path: Optional[str]    # path to generated PDF
    error: Optional[str]          # set by input_guard on failure, triggers early exit
