"""Tests for agent/edges.py conditional routing and graph structure."""

import pytest


class TestEdges:

    def test_should_continue_with_gaps(self):
        """Gaps present and loop under limit routes to deep_dive."""
        from agent.edges import should_continue

        state = {"gaps": ["missing financials"], "loop_count": 0}
        assert should_continue(state) == "deep_dive"

    def test_should_continue_at_max_loops(self):
        """At MAX_RESEARCH_LOOPS, routes to synthesise_report even with gaps."""
        from agent.edges import should_continue
        from config import MAX_RESEARCH_LOOPS

        state = {"gaps": ["still missing"], "loop_count": MAX_RESEARCH_LOOPS}
        assert should_continue(state) == "synthesise_report"

    def test_should_continue_no_gaps(self):
        """No gaps routes to synthesise_report regardless of loop count."""
        from agent.edges import should_continue

        state = {"gaps": [], "loop_count": 1}
        assert should_continue(state) == "synthesise_report"

    def test_should_continue_empty_gaps_at_zero_loops(self):
        """Empty gaps list at loop 0 routes to synthesise_report."""
        from agent.edges import should_continue

        state = {"gaps": [], "loop_count": 0}
        assert should_continue(state) == "synthesise_report"

    def test_route_after_input_guard_with_error(self):
        """State with error string routes to 'error'."""
        from agent.edges import route_after_input_guard

        assert route_after_input_guard({"error": "some error"}) == "error"

    def test_route_after_input_guard_no_error(self):
        """State with error=None and no cache hit routes to 'continue'."""
        from agent.edges import route_after_input_guard

        assert route_after_input_guard({"error": None}) == "continue"

    def test_route_after_input_guard_missing_key(self):
        """State missing 'error' key (falsy) routes to 'continue'."""
        from agent.edges import route_after_input_guard

        assert route_after_input_guard({}) == "continue"

    def test_route_after_input_guard_cache_hit(self):
        """Cache hit with no error routes to 'cache_hit'."""
        from agent.edges import route_after_input_guard

        assert route_after_input_guard({"error": None, "cache_hit": True}) == "cache_hit"

    def test_route_after_input_guard_error_beats_cache_hit(self):
        """Error takes precedence over cache_hit."""
        from agent.edges import route_after_input_guard

        assert route_after_input_guard({"error": "bad", "cache_hit": True}) == "error"


class TestGraphStructure:

    def test_graph_compiles(self):
        """The module-level graph object is not None after build."""
        from agent.graph import graph

        assert graph is not None

    def test_graph_has_all_nodes(self):
        """All required node names are present in the compiled graph."""
        from agent.graph import graph

        node_names = set(graph.nodes.keys())
        required = {
            "input_guard",
            "plan_research",
            "search_web",
            "fetch_documents",
            "extract_structured",
            "assess_gaps",
            "deep_dive",
            "synthesise_report",
            "output_guard",
            "report_builder",
        }
        assert required.issubset(node_names)
