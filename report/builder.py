"""LangGraph node: assembles report data and triggers PDF rendering."""

from pathlib import Path
from datetime import datetime
from uuid import uuid4
import re

from agent.state import AgentState
from config import REPORTS_DIR
from report.renderer import render_pdf


async def build_report(state: AgentState) -> dict:
    """
    Build the final PDF report from the synthesised state.

    Steps:
    1. Assemble report_data dict from state
    2. Generate output filename: {company_slug}_{YYYYMMDD}.pdf
    3. Call render_pdf(report_data, output_path)
    4. Return {"output_path": str(output_path)}
    5. On error: return {"output_path": None, "error": "render failed: {e}"}
    """
    company_name = state.get("company_name", "unknown")
    company_slug = re.sub(r'[^a-z0-9]+', '_', company_name.lower()).strip('_')
    date_str = datetime.now().strftime("%Y%m%d")
    # Short UUID prevents collisions when the same company is run twice on the same day.
    run_id = uuid4().hex[:8]
    filename = f"{company_slug}_{date_str}_{run_id}.pdf"
    output_path = REPORTS_DIR / filename

    report_data = {
        "company_name": company_name,
        "ssm_number": state.get("ssm_number"),
        "report_sections": state.get("report_sections", {}),
        "citations": state.get("citations", []),
        "extracted_data": state.get("extracted_data", {}),
        "generated_at": datetime.now().isoformat(),
    }

    try:
        render_pdf(report_data, output_path)
        return {"output_path": str(output_path)}
    except Exception as e:
        return {"output_path": None, "error": f"render failed: {e}"}
