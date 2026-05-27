"""Conditional routing logic for the LangGraph graph."""

from config import MAX_RESEARCH_LOOPS
from agent.state import AgentState


def should_continue(state: AgentState) -> str:
    """
    Conditional edge after assess_gaps.

    Returns:
        "deep_dive" — if there are gaps AND loop_count < MAX_RESEARCH_LOOPS
        "synthesise_report" — otherwise
    """
    gaps = state.get("gaps", [])
    loop_count = state.get("loop_count", 0)

    if gaps and loop_count < MAX_RESEARCH_LOOPS:
        return "deep_dive"
    return "synthesise_report"


def route_after_input_guard(state: AgentState) -> str:
    """
    Conditional edge after input_guard.

    Returns:
        "error" — if state["error"] is set, exit immediately
        "cache_hit" — if cached data already populated extracted_data, skip research
        "continue" — otherwise, proceed with full research pipeline
    """
    if state.get("error"):
        return "error"
    if state.get("cache_hit"):
        return "cache_hit"
    return "continue"
