"""7-day JSON cache for company profiles."""

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from config import CACHE_FILE

_TTL_DAYS = 7


def _load_cache() -> dict:
    """Load the cache file. Returns empty dict on missing or corrupt file."""
    path = Path(CACHE_FILE)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _save_cache(cache: dict) -> None:
    """Write cache to disk atomically (write temp then rename)."""
    path = Path(CACHE_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)
        os.replace(tmp_path, path)
    except Exception:
        # Clean up temp file if rename failed
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _cache_key(company_name: str) -> str:
    return company_name.strip().lower()


def get_cached(company_name: str) -> Optional[dict]:
    """Return cached profile if present and not older than TTL, else None.

    Returned shape: {"extracted_data": dict, "search_results": list[dict]}.
    Old flat-format entries (pre-search_results) are adapted on read.
    """
    key = _cache_key(company_name)
    cache = _load_cache()
    entry = cache.get(key)
    if entry is None:
        return None

    try:
        cached_at = datetime.fromisoformat(entry["cached_at"])
    except (KeyError, ValueError):
        return None

    # Make cached_at timezone-aware if it isn't
    if cached_at.tzinfo is None:
        cached_at = cached_at.replace(tzinfo=timezone.utc)

    if datetime.now(tz=timezone.utc) - cached_at > timedelta(days=_TTL_DAYS):
        return None

    data = entry.get("data") or {}
    # Backward compat: old entries stored extracted_data flat, with no search_results
    if "extracted_data" not in data:
        return {"extracted_data": data, "search_results": []}
    return data


def set_cached(
    company_name: str,
    extracted_data: dict,
    search_results: Optional[list[dict]] = None,
) -> None:
    """Store a company profile and its source snippets with the current timestamp."""
    key = _cache_key(company_name)
    cache = _load_cache()
    cache[key] = {
        "data": {
            "extracted_data": extracted_data,
            "search_results": search_results or [],
        },
        "cached_at": datetime.now(tz=timezone.utc).isoformat(),
    }
    _save_cache(cache)
