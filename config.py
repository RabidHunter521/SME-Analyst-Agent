"""
Central configuration for SME Analyst Agent.
All model names, storage paths, and env-derived constants live here.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Shell env vars take precedence over .env — safe for CI
load_dotenv()

# ---------------------------------------------------------------------------
# Model routing constants
# ---------------------------------------------------------------------------
MODEL_FAST = "claude-haiku-4-5-20251001"
MODEL_SMART = "claude-sonnet-4-6-20251101"

# ---------------------------------------------------------------------------
# Agent behaviour constants (all env-overridable for test runs)
# ---------------------------------------------------------------------------
MAX_RESEARCH_LOOPS = int(os.environ.get("MAX_RESEARCH_LOOPS", "3"))
TAVILY_SEARCH_DEPTH = os.environ.get("TAVILY_SEARCH_DEPTH", "advanced")  # "basic" | "advanced"
MAX_ASYNC_CONCURRENCY = int(os.environ.get("MAX_ASYNC_CONCURRENCY", "5"))

# ---------------------------------------------------------------------------
# Storage paths
# ---------------------------------------------------------------------------
BASE_DIR: Path = Path(__file__).parent
STORAGE_DIR: Path = BASE_DIR / "storage"
CHROMA_DIR: Path = STORAGE_DIR / "chroma_db"
REPORTS_DIR: Path = STORAGE_DIR / "reports"
CACHE_FILE: Path = STORAGE_DIR / "cache.json"
USAGE_LOG: Path = STORAGE_DIR / "usage_log.jsonl"

# Create storage directories on import if they don't exist
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# API keys and external service config (read from environment)
# ---------------------------------------------------------------------------
ANTHROPIC_API_KEY: str = os.environ.get("ANTHROPIC_API_KEY", "")
TAVILY_API_KEY: str = os.environ.get("TAVILY_API_KEY", "")

# LangSmith tracing (optional — missing keys disable tracing gracefully)
LANGSMITH_TRACING: str = os.environ.get("LANGSMITH_TRACING", "false")
LANGSMITH_API_KEY: str = os.environ.get("LANGSMITH_API_KEY", "")
LANGSMITH_PROJECT: str = os.environ.get("LANGSMITH_PROJECT", "sme-analyst-agent")

# ---------------------------------------------------------------------------
# Startup validation — fail fast with a clear message if required keys absent
# ---------------------------------------------------------------------------
if not ANTHROPIC_API_KEY:
    raise EnvironmentError("ANTHROPIC_API_KEY is not set. Add it to your .env file.")
if not TAVILY_API_KEY:
    raise EnvironmentError("TAVILY_API_KEY is not set. Add it to your .env file.")
