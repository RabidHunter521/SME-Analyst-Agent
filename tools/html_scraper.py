"""
Async HTML scraping with aiohttp + BeautifulSoup.
"""

import asyncio

import aiohttp
from bs4 import BeautifulSoup

from config import MAX_ASYNC_CONCURRENCY

_TIMEOUT = aiohttp.ClientTimeout(total=15)
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


async def scrape_url(url: str, session: aiohttp.ClientSession) -> dict:
    """Scrape a single URL.

    Returns {"url": str, "title": str, "content": str, "error": str|None}
    Strips script/style tags; joins all paragraph text.
    On failure returns the same shape with error set.
    """
    try:
        async with session.get(url, timeout=_TIMEOUT, headers=_HEADERS) as resp:
            resp.raise_for_status()
            html = await resp.text()

        soup = BeautifulSoup(html, "html.parser")

        # Remove noise tags
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        paragraphs = [p.get_text(separator=" ", strip=True) for p in soup.find_all("p")]
        content = "\n".join(p for p in paragraphs if p)

        return {"url": url, "title": title, "content": content, "error": None}

    except Exception as exc:
        return {"url": url, "title": "", "content": "", "error": str(exc)}


async def scrape_many(urls: list[str]) -> list[dict]:
    """Scrape multiple URLs concurrently with one shared session.

    Failed scrapes return an error dict rather than raising exceptions.
    """
    semaphore = asyncio.Semaphore(MAX_ASYNC_CONCURRENCY)

    async def _bounded_scrape(url: str, session: aiohttp.ClientSession) -> dict:
        async with semaphore:
            return await scrape_url(url, session)

    async with aiohttp.ClientSession() as session:
        results = await asyncio.gather(
            *[_bounded_scrape(url, session) for url in urls],
            return_exceptions=True,
        )

    return [
        r if isinstance(r, dict) else {"url": urls[i], "title": "", "content": "", "error": str(r)}
        for i, r in enumerate(results)
    ]
