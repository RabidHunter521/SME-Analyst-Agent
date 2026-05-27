"""Model routing — change which model handles a task here only."""

from functools import lru_cache

from langchain_anthropic import ChatAnthropic
from config import MODEL_FAST, MODEL_SMART


@lru_cache(maxsize=None)
def get_model(task: str) -> ChatAnthropic:
    """Return the appropriate ChatAnthropic model for the given task.

    Cached so all callers for the same task share one client (and one httpx
    connection pool) for the lifetime of the process.
    """
    smart_tasks = {"synthesis", "final_report"}
    model_name = MODEL_SMART if task in smart_tasks else MODEL_FAST
    return ChatAnthropic(
        model=model_name,
        temperature=0,
        max_tokens=4096,
    )
