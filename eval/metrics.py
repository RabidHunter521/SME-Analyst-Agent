"""Evaluation metrics for SME Analyst Agent report quality."""


def section_coverage_score(report_sections: dict, expected_sections: list[str]) -> float:
    """
    Score 0.0–1.0: fraction of expected sections that are non-empty in the report.
    """
    if not expected_sections:
        return 1.0
    present = sum(
        1 for s in expected_sections
        if report_sections.get(s)
    )
    return present / len(expected_sections)


def citation_coverage(citations: list[dict], report_sections: dict) -> float:
    """
    Score 0.0–1.0: ratio of citation count to number of non-empty sections.
    Capped at 1.0. Returns 0.0 if no sections.
    """
    non_empty_sections = sum(1 for v in report_sections.values() if v)
    if non_empty_sections == 0:
        return 0.0
    ratio = len(citations) / non_empty_sections
    return min(ratio, 1.0)


def overall_score(
    section_coverage: float,
    citation_cov: float,
    weights: dict | None = None,
) -> float:
    """
    Weighted average. Default weights: section_coverage=0.6, citation_coverage=0.4
    """
    if weights is None:
        weights = {"section_coverage": 0.6, "citation_coverage": 0.4}
    return (
        section_coverage * weights["section_coverage"]
        + citation_cov * weights["citation_coverage"]
    )


def evaluate_report(state: dict, test_case: dict) -> dict:
    """
    Run all metrics for a completed agent state against a test case.
    Returns:
    {
        "company_input": str,
        "section_coverage": float,
        "citation_coverage": float,
        "overall_score": float,
        "passed": bool,  # overall_score >= 0.5
    }
    """
    report_sections = state.get("report_sections") or {}
    citations = state.get("citations") or []
    expected_sections = test_case.get("expected_sections") or []

    sc = section_coverage_score(report_sections, expected_sections)
    cit = citation_coverage(citations, report_sections)
    score = overall_score(sc, cit)

    return {
        "company_input": test_case.get("company_input", ""),
        "section_coverage": sc,
        "citation_coverage": cit,
        "overall_score": score,
        "passed": score >= 0.5,
    }
