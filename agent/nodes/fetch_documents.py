"""Concurrently scrape HTML and parse PDFs from search result URLs."""

import asyncio

from agent.state import AgentState
from tools.html_scraper import scrape_many
from tools.pdf_loader import load_pdfs_from_urls


async def fetch_documents(state: AgentState) -> dict:
    """Concurrently scrape HTML and parse PDFs from search result URLs."""
    search_results = state.get("search_results", [])

    # Split URLs into PDF and HTML buckets
    pdf_urls: list[str] = []
    html_urls: list[str] = []
    for result in search_results:
        url = result.get("url", "")
        if not url:
            continue
        if url.lower().endswith(".pdf"):
            pdf_urls.append(url)
        else:
            html_urls.append(url)

    # Fetch both concurrently
    html_results, pdf_results = await asyncio.gather(
        scrape_many(html_urls),
        load_pdfs_from_urls(pdf_urls),
    )

    # Build URL -> full_content lookup
    full_content_map: dict[str, str] = {}
    for item in html_results:
        url = item.get("url", "")
        content = item.get("content", "")
        if url and content:
            full_content_map[url] = content

    for item in pdf_results:
        url = item.get("url", "")
        content = item.get("content", "")
        if url and content:
            full_content_map[url] = content

    # Enrich search_results with full_content where available
    enriched: list[dict] = []
    for result in search_results:
        url = result.get("url", "")
        enriched_result = dict(result)
        if url in full_content_map:
            enriched_result["full_content"] = full_content_map[url]
        enriched.append(enriched_result)

    return {"search_results": enriched}
