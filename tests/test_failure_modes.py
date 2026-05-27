"""Failure-mode tests: how the system behaves when calls fail or input is hostile."""

import re
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_state(**overrides):
    defaults = {
        "company_input": "Acme Sdn Bhd",
        "company_name": "Acme Sdn Bhd",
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


class TestSynthesisFailure:
    """If all 8 synthesis calls fail, every section gets a placeholder — not a crash."""

    @pytest.mark.asyncio
    async def test_all_synthesis_calls_fail_produces_placeholders(self):
        from agent.nodes.synthesise_report import synthesise_report

        # structured_model.ainvoke always raises — simulates credit exhaustion
        fake_model = MagicMock()
        fake_structured = MagicMock()
        fake_structured.ainvoke = AsyncMock(side_effect=Exception("credit balance too low"))
        fake_model.with_structured_output.return_value = fake_structured
        fake_model.model = "claude-sonnet-4-6-20251101"

        with patch("agent.nodes.synthesise_report.get_model", return_value=fake_model):
            state = _make_state(
                search_results=[{"title": "T", "url": "https://a", "content": "x"}],
                extracted_data={"company_name": "Acme Sdn Bhd"},
            )
            result = await synthesise_report(state)

        sections = result["report_sections"]
        assert len(sections) == 8
        for key, text in sections.items():
            assert text.startswith("Data unavailable"), f"{key!r} did not fall back: {text!r}"
        # Credit error wording reaches the user
        assert "credits exhausted" in sections["executive_summary"].lower()
        # No citations should be produced when every call failed
        assert result["citations"] == []


class TestRendererHostileInput:
    """The renderer must survive HTML-like characters and oversized strings in LLM output."""

    def test_renders_section_text_with_angle_brackets(self, tmp_path: Path):
        from report.renderer import render_pdf

        hostile = (
            "Revenue dropped <50% YoY & profit margin shrank. "
            "CEO said \"we'll fix it\" <emphasis> in Q3 statement [1]."
        )
        report_data = {
            "company_name": "Acme & Sons <Holdings>",
            "ssm_number": "199801012345",
                "report_sections": {"executive_summary": hostile},
            "citations": [
                {"id": 1, "title": "Q3 Report <draft>", "url": "https://x.test/?a=1&b=2",
                 "quote": "we'll fix <it>"},
            ],
            "extracted_data": {},
            "generated_at": "2026-05-27T10:00:00",
        }

        out = tmp_path / "hostile.pdf"
        render_pdf(report_data, out)

        assert out.exists()
        assert out.stat().st_size > 1000  # not an empty/aborted PDF

    def test_renders_realistic_section_with_markup_chars(self, tmp_path: Path):
        """A multi-paragraph section laced with markup characters renders cleanly."""
        from report.renderer import render_pdf

        # Roughly the size of a real LLM-generated section — ~2KB across several paragraphs.
        para = (
            "Revenue grew <strong> by 12% YoY (RM 5M -> RM 5.6M) & operating margin "
            "expanded [1]. Management cited supply-chain wins; <competitor> A & B both "
            "lost share. Risk: customer concentration > 40% in single account [2]."
        )
        section_text = "\n\n".join([para] * 4)

        report_data = {
            "company_name": "Acme",
            "ssm_number": None,
                "report_sections": {
                "executive_summary": section_text,
                "red_flags_and_risks": "Several & <issues> identified.",
            },
            "citations": [
                {"id": 1, "title": "Q3 <draft>", "url": "https://x.test/?a=1&b=2", "quote": ""},
                {"id": 2, "title": "Reuters", "url": "https://reuters.test", "quote": "concentration <risk>"},
            ],
            "extracted_data": {},
            "generated_at": "2026-05-27T10:00:00",
        }

        out = tmp_path / "realistic.pdf"
        render_pdf(report_data, out)

        assert out.exists()
        assert out.stat().st_size > 1000

    def test_renders_oversize_section_splits_across_pages(self, tmp_path: Path):
        """A section taller than one page must split, not raise LayoutError."""
        from report.renderer import render_pdf

        # ~100KB of paragraphs in a single section — far larger than one page.
        chunk = "Lorem ipsum & <unclosed> dolor sit amet [1]. " * 50
        huge = "\n\n".join([chunk] * 40)

        report_data = {
            "company_name": "Acme",
            "ssm_number": None,
            "report_sections": {
                "red_flags_and_risks": huge,
            },
            "citations": [],
            "extracted_data": {},
            "generated_at": "2026-05-27T10:00:00",
        }

        out = tmp_path / "oversize.pdf"
        render_pdf(report_data, out)
        assert out.exists()
        assert out.stat().st_size > 5000

    def test_renders_when_all_sections_missing(self, tmp_path: Path):
        """Empty report_sections should yield placeholders, never crash."""
        from report.renderer import render_pdf

        report_data = {
            "company_name": "Acme",
            "ssm_number": None,
                "report_sections": {},
            "citations": [],
            "extracted_data": {},
            "generated_at": "2026-05-27T10:00:00",
        }

        out = tmp_path / "empty.pdf"
        render_pdf(report_data, out)
        assert out.exists()


class TestBuildReportFilename:
    """build_report must produce unique filenames for concurrent same-day runs."""

    @pytest.mark.asyncio
    async def test_filename_includes_run_uuid(self, tmp_path, monkeypatch):
        from report import builder

        monkeypatch.setattr(builder, "REPORTS_DIR", tmp_path)
        monkeypatch.setattr(builder, "render_pdf", lambda data, path: path.write_bytes(b"%PDF-1.4 stub"))

        state = _make_state(company_name="Acme Sdn Bhd")

        result1 = await builder.build_report(state)
        result2 = await builder.build_report(state)

        assert result1["output_path"] != result2["output_path"]
        # 8-char hex UUID suffix between date and .pdf
        assert re.search(r"_[0-9a-f]{8}\.pdf$", result1["output_path"])
        assert re.search(r"_[0-9a-f]{8}\.pdf$", result2["output_path"])


class TestScraperGarbageInput:
    """html_scraper must not crash on malformed HTML or oversized responses."""

    @pytest.mark.asyncio
    async def test_malformed_html_returns_dict(self):
        """Scraper accepts broken markup without raising."""
        from tools.html_scraper import scrape_url

        garbage = b"<html><body><p>hello <unclosed <<<&&& </body" * 1000

        class FakeResponse:
            def __init__(self, body):
                self._body = body

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            def raise_for_status(self):
                return None

            async def text(self):
                return self._body.decode("utf-8", errors="replace")

        class FakeSession:
            def get(self, url, **kwargs):
                return FakeResponse(garbage)

        result = await scrape_url("https://x.test", FakeSession())

        assert isinstance(result, dict)
        assert result["error"] is None
        assert "url" in result and "content" in result
