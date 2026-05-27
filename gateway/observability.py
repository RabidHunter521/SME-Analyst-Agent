"""LangSmith tracing setup — never raises, degrades gracefully if unavailable."""

import os

try:
    from config import LANGSMITH_API_KEY, LANGSMITH_PROJECT, LANGSMITH_TRACING
except Exception:
    LANGSMITH_TRACING = "false"
    LANGSMITH_API_KEY = ""
    LANGSMITH_PROJECT = "sme-analyst-agent"


def configure_langsmith() -> bool:
    """
    Set LANGSMITH_TRACING and LANGSMITH_API_KEY env vars from config.

    Returns True if LangSmith is configured, False if keys are missing.
    Never raises.
    """
    try:
        if not LANGSMITH_API_KEY:
            return False

        os.environ["LANGSMITH_TRACING"] = LANGSMITH_TRACING
        os.environ["LANGSMITH_API_KEY"] = LANGSMITH_API_KEY
        os.environ["LANGSMITH_PROJECT"] = LANGSMITH_PROJECT
        return True
    except Exception:
        return False


def get_run_metadata(
    company_name: str,
    node_name: str,
    model_name: str,
    task_type: str,
) -> dict:
    """
    Return a metadata dict for LangSmith traces.

    Never raises — returns empty dict on any error.
    """
    try:
        return {
            "company_name": company_name,
            "node_name": node_name,
            "model_name": model_name,
            "task_type": task_type,
            "project": LANGSMITH_PROJECT,
        }
    except Exception:
        return {}
