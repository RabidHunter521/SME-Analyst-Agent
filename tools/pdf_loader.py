"""
Async PDF text extraction using pypdf.
Downloads PDF bytes via aiohttp, extracts text from all pages.
"""

import asyncio
import io
from pathlib import Path

import aiohttp
from pypdf import PdfReader

from config import MAX_ASYNC_CONCURRENCY

_TIMEOUT = aiohttp.ClientTimeout(total=30)
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


async def load_pdf_from_url(url: str, session: aiohttp.ClientSession) -> dict:
    """Download and extract text from a PDF URL.

    Returns {"url": str, "content": str, "pages": int, "error": str|None}
    On failure returns the same shape with error set.
    """
    try:
        async with session.get(url, timeout=_TIMEOUT, headers=_HEADERS) as resp:
            resp.raise_for_status()
            pdf_bytes = await resp.read()

        reader = PdfReader(io.BytesIO(pdf_bytes))
        page_texts = [page.extract_text() or "" for page in reader.pages]
        content = "\n".join(page_texts)

        return {"url": url, "content": content, "pages": len(reader.pages), "error": None}

    except Exception as exc:
        return {"url": url, "content": "", "pages": 0, "error": str(exc)}


async def load_pdfs_from_urls(urls: list[str]) -> list[dict]:
    """Load multiple PDFs concurrently with one shared session.

    Failed loads return an error dict rather than raising exceptions.
    """
    semaphore = asyncio.Semaphore(MAX_ASYNC_CONCURRENCY)

    async def _bounded_load(url: str, session: aiohttp.ClientSession) -> dict:
        async with semaphore:
            return await load_pdf_from_url(url, session)

    async with aiohttp.ClientSession() as session:
        results = await asyncio.gather(
            *[_bounded_load(url, session) for url in urls],
            return_exceptions=True,
        )

    return [
        r if isinstance(r, dict) else {"url": urls[i], "content": "", "pages": 0, "error": str(r)}
        for i, r in enumerate(results)
    ]
