"""LangGraph StateGraph definition for the SME Analyst Agent."""

from langgraph.graph import StateGraph, END
from agent.state import AgentState

# Import all nodes
from guardrails.input_guard import input_guard
from guardrails.output_guard import output_guard
from agent.nodes.plan_research import plan_research
from agent.nodes.search_web import search_web
from agent.nodes.fetch_documents import fetch_documents
from agent.nodes.extract_structured import extract_structured
from agent.nodes.assess_gaps import assess_gaps
from agent.nodes.deep_dive import deep_dive
from agent.nodes.synthesise_report import synthesise_report
from report.builder import build_report
from agent.edges import should_continue, route_after_input_guard


def build_graph() -> StateGraph:
    """Build and compile the LangGraph StateGraph."""
    graph = StateGraph(AgentState)

    # Add all nodes
    graph.add_node("input_guard", input_guard)
    graph.add_node("plan_research", plan_research)
    graph.add_node("search_web", search_web)
    graph.add_node("fetch_documents", fetch_documents)
    graph.add_node("extract_structured", extract_structured)
    graph.add_node("assess_gaps", assess_gaps)
    graph.add_node("deep_dive", deep_dive)
    graph.add_node("synthesise_report", synthesise_report)
    graph.add_node("output_guard", output_guard)
    graph.add_node("report_builder", build_report)

    # Set entry point
    graph.set_entry_point("input_guard")

    # Conditional edge after input_guard: error exits, cache hit skips to synthesis,
    # otherwise proceed with full research pipeline.
    graph.add_conditional_edges(
        "input_guard",
        route_after_input_guard,
        {
            "error": END,
            "cache_hit": "synthesise_report",
            "continue": "plan_research",
        }
    )

    # Linear edges
    graph.add_edge("plan_research", "search_web")
    graph.add_edge("search_web", "fetch_documents")
    graph.add_edge("fetch_documents", "extract_structured")
    graph.add_edge("extract_structured", "assess_gaps")

    # Conditional edge after assess_gaps
    graph.add_conditional_edges(
        "assess_gaps",
        should_continue,
        {
            "deep_dive": "deep_dive",
            "synthesise_report": "synthesise_report",
        }
    )

    # After deep_dive, go back to extract_structured (re-run extraction pipeline)
    graph.add_edge("deep_dive", "extract_structured")

    # Post-synthesis
    graph.add_edge("synthesise_report", "output_guard")
    graph.add_edge("output_guard", "report_builder")
    graph.add_edge("report_builder", END)

    return graph.compile()


# Module-level compiled graph instance
graph = build_graph()
