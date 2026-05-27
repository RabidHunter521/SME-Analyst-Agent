"""Run all research questions as concurrent Tavily searches."""

from agent.state import AgentState
from tools.web_search import search_many


async def search_web(state: AgentState) -> dict:
    """Run all research questions as concurrent Tavily searches."""
    company_name = state["company_name"]
    research_plan = state.get("research_plan", [])

    # Build query list: research questions + supplementary financial queries
    queries = list(research_plan) + [
        f"{company_name} annual report",
        f"{company_name} financial results",
    ]

    # search_many returns list[list[dict]] — one inner list per query
    results_per_query = await search_many(queries)

    # Flatten and deduplicate by URL
    seen_urls: set[str] = set()
    unique_results: list[dict] = []
    for result_list in results_per_query:
        for result in result_list:
            url = result.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                result["loop_iteration"] = 0
                unique_results.append(result)

    return {"search_results": unique_results}
