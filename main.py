"""
SME Analyst Agent — entry point.

Usage:
    python main.py "Truman Healthcare"
    python main.py --company "Secret Recipe"
"""

import asyncio
import argparse
import sys


async def run_agent(company_input: str) -> dict:
    """Run the full agent pipeline for a company."""
    # Lazy imports — keeps startup fast and avoids config validation before argparse
    from gateway.observability import configure_langsmith
    from gateway.cache import get_cached, set_cached
    from gateway.logger import print_summary
    from agent.graph import graph
    from config import LANGSMITH_PROJECT

    # Step 1: Configure LangSmith
    langsmith_active = configure_langsmith()
    if langsmith_active:
        print(f"[langsmith] Tracing enabled — project: {LANGSMITH_PROJECT}")

    # Step 2: Check cache
    cached = get_cached(company_input)
    if cached:
        print(f"[cache] Found cached profile for '{company_input}' (7-day TTL).")
        print("Generating report from cache...")
        # Build initial state from cached data — skip research, go straight to synthesis.
        # input_guard still runs to validate input, then conditional edge routes cache_hit
        # directly to synthesise_report (skipping plan/search/fetch/extract/assess_gaps).
        cached_extracted = cached.get("extracted_data", {})
        cached_search_results = cached.get("search_results", [])
        initial_state: dict = {
            "company_input": company_input,
            "company_name": cached_extracted.get("company_name", company_input),
            "ssm_number": cached_extracted.get("ssm_number"),
            "research_plan": [],
            "search_results": cached_search_results,
            "extracted_data": cached_extracted,
            "gaps": [],
            "loop_count": 0,
            "cache_hit": True,
            "report_sections": {},
            "citations": [],
            "output_path": None,
            "error": None,
        }
    else:
        print(f"Researching {company_input}...")
        initial_state = {
            "company_input": company_input,
            "company_name": company_input,
            "ssm_number": None,
            "research_plan": [],
            "search_results": [],
            "extracted_data": {},
            "gaps": [],
            "loop_count": 0,
            "cache_hit": False,
            "report_sections": {},
            "citations": [],
            "output_path": None,
            "error": None,
        }

    # Step 4: Invoke graph
    print("Generating report...")
    final_state = await graph.ainvoke(initial_state)

    # Step 5: Handle errors
    if final_state.get("error"):
        print(f"\nError: {final_state['error']}")
        return final_state

    print("Done.")

    # Step 7: Cache extracted data and a citation-ready projection of search results.
    # Project each source down to {title, url, content[:500]} so cache.json stays small
    # but synthesise_report can still build citations on cache hits.
    extracted = final_state.get("extracted_data")
    if extracted:
        search_results = final_state.get("search_results") or []
        cached_sources = [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": (r.get("content") or r.get("full_content") or "")[:500],
            }
            for r in search_results
            if r.get("url")
        ]
        set_cached(company_input, extracted, cached_sources)

    # Step 8: Print cost summary
    company_name = final_state.get("company_name", company_input)
    print_summary(company_name)

    return final_state


def main():
    parser = argparse.ArgumentParser(
        description="SME Analyst Agent — Malaysian company intelligence reports"
    )
    parser.add_argument("company", nargs="?", help="Company name or SSM number")
    parser.add_argument("--company", "-c", dest="company_flag", help="Company name or SSM number")

    args = parser.parse_args()
    company_input = args.company or args.company_flag

    if not company_input:
        parser.print_help()
        sys.exit(1)

    result = asyncio.run(run_agent(company_input))

    if result and result.get("output_path"):
        print(f"\nReport: {result['output_path']}")
    elif result and result.get("error"):
        print(f"\nFailed: {result['error']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
