"""
Tavily web search wrapper with async concurrency control.
"""

import asyncio
from typing import Any

from tavily import AsyncTavilyClient

from config import TAVILY_API_KEY, TAVILY_SEARCH_DEPTH, MAX_ASYNC_CONCURRENCY
from gateway.retry import async_with_retry


async def search(query: str, max_results: int = 5) -> list[dict]:
    """Search the web using Tavily. Returns list of result dicts.

    Each result: {"title": str, "url": str, "content": str, "score": float}
    On failure: returns []
    """
    try:
        client = AsyncTavilyClient(api_key=TAVILY_API_KEY)
        response = await async_with_retry(
            lambda: client.search(
                query=query,
                search_depth=TAVILY_SEARCH_DEPTH,
                max_results=max_results,
            )
        )
        results = response.get("results", [])
        return [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
                "score": r.get("score", 0.0),
            }
            for r in results
        ]
    except Exception as exc:
        return []


async def search_many(queries: list[str], max_results: int = 5) -> list[list[dict]]:
    """Run multiple searches concurrently with semaphore limiting.

    Failed searches return [] rather than raising exceptions.
    """
    semaphore = asyncio.Semaphore(MAX_ASYNC_CONCURRENCY)

    async def _bounded_search(query: str) -> list[dict]:
        async with semaphore:
            return await search(query, max_results=max_results)

    results = await asyncio.gather(
        *[_bounded_search(q) for q in queries],
        return_exceptions=True,
    )

    return [r if isinstance(r, list) else [] for r in results]
