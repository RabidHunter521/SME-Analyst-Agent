"""Evaluation runner — runs agent against all test cases and reports scores."""

import asyncio
import json
from pathlib import Path
from eval.metrics import evaluate_report
from eval.report_eval import summarise_report

TEST_CASES_PATH = Path(__file__).parent / "test_cases" / "companies.json"


async def run_single(test_case: dict) -> dict:
    """Run agent for one test case. Returns evaluated result dict."""
    from agent.graph import graph

    initial_state = {
        "company_input": test_case["company_input"],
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

    final_state = await graph.ainvoke(initial_state)
    return evaluate_report(final_state, test_case)


async def run_all() -> list[dict]:
    """Run all test cases sequentially and print results."""
    test_cases = json.loads(TEST_CASES_PATH.read_text())
    results = []
    for tc in test_cases:
        print(f"\nEvaluating: {tc['company_input']}...")
        result = await run_single(tc)
        results.append(result)
        print(f"  Score: {result['overall_score']:.2f} | Passed: {result['passed']}")
    return results


if __name__ == "__main__":
    asyncio.run(run_all())
