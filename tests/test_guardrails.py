"""Tests for guardrails/input_guard.py and guardrails/output_guard.py."""

import pytest
from unittest.mock import AsyncMock, patch


def _make_state(**overrides):
    """Minimal AgentState dict for guardrail tests."""
    defaults = {
        "company_input": "",
        "company_name": "",
        "ssm_number": None,
        "research_plan": [],
        "search_results": [],
        "extracted_data": {},
        "gaps": [],
        "loop_count": 0,
        "cache_hit": False,
        "report_sections": {},
        "citations": [],
        "output_path": None,
        "error": None,
    }
    defaults.update(overrides)
    return defaults


class TestInputGuard:

    @pytest.mark.asyncio
    async def test_empty_input_returns_error(self):
        """Empty company_input sets error field."""
        from guardrails.input_guard import input_guard

        state = _make_state(company_input="   ")
        result = await input_guard(state)

        assert result["error"] is not None
        assert "empty" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_valid_company_resolves(self):
        """Valid company name with search results resolves correctly."""
        from guardrails.input_guard import input_guard

        fake_results = [
            {"title": "Truman Healthcare Sdn Bhd", "url": "https://example.com", "content": "Healthcare company"},
            {"title": "Truman Healthcare - About", "url": "https://example2.com", "content": "More info"},
        ]

        with patch("guardrails.input_guard.search", new=AsyncMock(return_value=fake_results)):
            state = _make_state(company_input="Truman Healthcare")
            result = await input_guard(state)

        assert result["error"] is None
        assert result["company_name"] == "Truman Healthcare"

    @pytest.mark.asyncio
    async def test_no_search_results_returns_error(self):
        """Zero search results triggers not-found error."""
        from guardrails.input_guard import input_guard

        with patch("guardrails.input_guard.search", new=AsyncMock(return_value=[])):
            state = _make_state(company_input="NonExistentCompanyXYZ")
            result = await input_guard(state)

        assert result["error"] is not None
        assert "not found" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_ssm_number_detected(self):
        """Input matching SSM number pattern sets ssm_number field."""
        from guardrails.input_guard import input_guard

        fake_results = [
            {"title": "Truman Healthcare Sdn Bhd", "url": "https://example.com", "content": "Healthcare company"},
        ]

        with patch("guardrails.input_guard.search", new=AsyncMock(return_value=fake_results)):
            state = _make_state(company_input="123456-X")
            result = await input_guard(state)

        assert result.get("ssm_number") == "123456-X"


class TestOutputGuard:

    @pytest.mark.asyncio
    async def test_dangling_marker_flagged(self):
        """A [N] marker with no matching citation gets [UNVERIFIED] appended."""
        from guardrails.output_guard import output_guard

        state = _make_state(
            report_sections={"executive_summary": "Revenue was RM 5,000,000 [3] last year."},
            citations=[{"id": 1, "title": "T", "url": "https://a", "quote": ""}],
        )
        result = await output_guard(state)

        assert "[3] [UNVERIFIED]" in result["report_sections"]["executive_summary"]

    @pytest.mark.asyncio
    async def test_valid_marker_not_flagged(self):
        """A [N] marker matching a citation id is left untouched."""
        from guardrails.output_guard import output_guard

        state = _make_state(
            report_sections={"executive_summary": "Revenue was RM 5,000 [1] last year."},
            citations=[{"id": 1, "title": "T", "url": "https://a", "quote": ""}],
        )
        result = await output_guard(state)

        assert "[UNVERIFIED]" not in result["report_sections"]["executive_summary"]

    @pytest.mark.asyncio
    async def test_error_placeholder_passes_through(self):
        """Section starting with 'Data unavailable' is not annotated."""
        from guardrails.output_guard import output_guard

        state = _make_state(
            report_sections={"executive_summary": "Data unavailable — section could not be generated."},
            citations=[],
        )
        result = await output_guard(state)

        assert result["report_sections"]["executive_summary"] == (
            "Data unavailable — section could not be generated."
        )
