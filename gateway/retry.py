"""Async retry helper with exponential backoff + jitter for transient failures."""

import asyncio
import random
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")

_TRANSIENT_MARKERS = ("rate", "429", "503", "502", "504", "timeout", "overload", "connection")


def _is_transient(exc: BaseException) -> bool:
    """True for rate limits, server errors, and network blips."""
    name = type(exc).__name__.lower()
    if "ratelimit" in name or "timeout" in name or "connection" in name:
        return True
    msg = str(exc).lower()
    return any(marker in msg for marker in _TRANSIENT_MARKERS)


async def async_with_retry(
    fn: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 8.0,
) -> T:
    """Call `fn()` up to `attempts` times. Retry only on transient errors.

    Non-transient exceptions propagate immediately. On the final failed attempt,
    the original exception is re-raised so callers can fall through to their
    existing error handling.
    """
    last_exc: BaseException | None = None
    for attempt in range(attempts):
        try:
            return await fn()
        except Exception as exc:
            last_exc = exc
            if not _is_transient(exc) or attempt == attempts - 1:
                raise
            delay = min(base_delay * (2 ** attempt), max_delay)
            delay += random.uniform(0, delay * 0.25)
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc
