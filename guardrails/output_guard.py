"""Output guard — runs after synthesise_report. Validates citation markers."""

import re

from agent.state import AgentState

_MARKER_RE = re.compile(r"\[(\d+)\]")


def _flag_dangling_markers(text: str, valid_ids: set[int]) -> str:
    """Append [UNVERIFIED] after any [N] marker whose N has no matching citation."""
    def _replace(match: re.Match) -> str:
        marker_id = int(match.group(1))
        if marker_id in valid_ids:
            return match.group(0)
        return f"{match.group(0)} [UNVERIFIED]"
    return _MARKER_RE.sub(_replace, text)


async def output_guard(state: AgentState) -> dict:
    """Validate that every inline [N] citation marker maps to a known citation.

    Markers without a matching citation get an [UNVERIFIED] tag appended.
    """
    report_sections: dict = state.get("report_sections") or {}
    citations: list = state.get("citations") or []
    valid_ids: set[int] = {int(c["id"]) for c in citations if "id" in c}

    updated_sections: dict = {}
    for section_name, content in report_sections.items():
        if not isinstance(content, str):
            updated_sections[section_name] = content
            continue
        if content.startswith("Data unavailable"):
            updated_sections[section_name] = content
            continue
        updated_sections[section_name] = _flag_dangling_markers(content, valid_ids)

    return {"report_sections": updated_sections}
