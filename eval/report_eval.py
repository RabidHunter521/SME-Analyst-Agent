"""Single-report evaluation utilities."""


def summarise_report(state: dict) -> dict:
    """
    Return a concise summary of report quality for display.
    Output:
    {
        "company_name": str,
        "sections_generated": int,
        "citation_count": int,
        "output_path": str | None,
        "error": str | None,
    }
    """
    report_sections = state.get("report_sections") or {}
    citations = state.get("citations") or []

    non_empty_sections = {k: v for k, v in report_sections.items() if v}
    sections_generated = len(non_empty_sections)

    return {
        "company_name": state.get("company_name") or state.get("company_input", ""),
        "sections_generated": sections_generated,
        "citation_count": len(citations),
        "output_path": state.get("output_path"),
        "error": state.get("error"),
    }


def compare_reports(state_a: dict, state_b: dict) -> dict:
    """
    Compare two report states. Return delta dict:
    {
        "sections_delta": int,         # state_b - state_a section count
        "citation_delta": int,
    }
    """
    summary_a = summarise_report(state_a)
    summary_b = summarise_report(state_b)

    return {
        "sections_delta": summary_b["sections_generated"] - summary_a["sections_generated"],
        "citation_delta": summary_b["citation_count"] - summary_a["citation_count"],
    }
