"""LangChain callback that captures token usage for wrapped LLM calls.

`with_structured_output` and other LangChain wrappers don't expose
`usage_metadata` on the returned object, so the only reliable way to count
tokens for those calls is via the callback `on_llm_end` hook.
"""

from typing import Any

from langchain_core.callbacks.base import AsyncCallbackHandler


class TokenUsageCallback(AsyncCallbackHandler):
    """Accumulates input/output token counts across one or more LLM calls."""

    def __init__(self) -> None:
        self.input_tokens: int = 0
        self.output_tokens: int = 0

    async def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        # langchain_anthropic surfaces usage in two places depending on path:
        # response.llm_output["usage"], or generations[0][0].message.usage_metadata
        usage: dict | None = None

        llm_output = getattr(response, "llm_output", None)
        if isinstance(llm_output, dict):
            usage = llm_output.get("usage") or llm_output.get("token_usage")

        if not usage:
            try:
                gen = response.generations[0][0]
                msg = getattr(gen, "message", None)
                meta = getattr(msg, "usage_metadata", None) if msg else None
                if isinstance(meta, dict):
                    usage = meta
            except (AttributeError, IndexError):
                pass

        if not isinstance(usage, dict):
            return

        self.input_tokens += int(usage.get("input_tokens", 0) or 0)
        self.output_tokens += int(usage.get("output_tokens", 0) or 0)
