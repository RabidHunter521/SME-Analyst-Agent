"""Run targeted searches for identified information gaps."""

from agent.state import AgentState
from tools.web_search import search_many


async def deep_dive(state: AgentState) -> dict:
    """Run targeted searches for identified gaps."""
    company_name = state["company_name"]
    gaps = state.get("gaps", [])
    existing_results = state.get("search_results", [])
    current_iteration = state.get("loop_count", 0)

    if not gaps:
        return {"search_results": existing_results}

    queries = [f"{company_name} {gap}" for gap in gaps]
    results_per_query = await search_many(queries)

    # Build set of already-seen URLs for deduplication
    seen_urls: set[str] = {r.get("url", "") for r in existing_results if r.get("url")}

    new_results: list[dict] = []
    for result_list in results_per_query:
        for result in result_list:
            url = result.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                result["loop_iteration"] = current_iteration
                new_results.append(result)

    return {"search_results": existing_results + new_results}
