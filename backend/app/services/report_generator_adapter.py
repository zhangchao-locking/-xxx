"""Report generation: LLM adapter when configured, rules fallback."""

from typing import Any

from app.core.config import get_settings
from app.services.report_findings_builder import (
    annotation_basis_note,
    build_findings_block,
    build_impression_line,
)
from app.services.report_llm_adapter import generate_with_llm
from app.services.report_us_builder import (
    build_us_findings_block,
    build_us_impression_line,
    is_us_study,
)


def _rules_body(structured_input: dict[str, Any], template_code: str) -> dict[str, Any]:
    patient = structured_input.get("patient") or {}
    study = structured_input.get("study") or {}
    metrics = structured_input.get("lesion_metrics") or []
    sources = structured_input.get("annotation_sources") or []

    if template_code == "us_thyroid_v1" or is_us_study(structured_input):
        findings_text = build_us_findings_block(structured_input)
        impression = build_us_impression_line(structured_input)
    else:
        findings_text = build_findings_block(structured_input)
        impression = build_impression_line(structured_input)
    if metrics and not structured_input.get("is_revision_based"):
        impression += " 见上述量化指标。"

    sections = {
        "clinical_info": f"患者：{patient.get('name') or '—'}（ID: {patient.get('id') or '—'}）",
        "exam_info": (
            f"检查日期：{study.get('study_date') or '—'}；"
            f"描述：{study.get('study_description') or '—'}；"
            f"模态：{study.get('modalities') or '—'}"
        ),
        "findings": findings_text,
        "impression": impression,
        "recommendation": "建议临床科室结合病史处置。",
        "template_code": template_code,
        "generator": "rules",
        "report_generation_mode": "template",
        "annotation_sources": sources,
        "annotation_basis_note": annotation_basis_note(structured_input),
        "disclaimer": "本报告为模板辅助草稿，须经有资质医师审核后方可作为正式报告。",
    }

    html = (
        f"<h1>影像诊断报告</h1>"
        f"<h2>临床信息</h2><p>{sections['clinical_info']}</p>"
        f"<h2>检查信息</h2><p>{sections['exam_info']}</p>"
        f"<h2>影像所见</h2><p>{sections['findings'].replace(chr(10), '<br/>')}</p>"
        f"<h2>诊断意见</h2><p>{sections['impression']}</p>"
        f"<h2>建议</h2><p>{sections['recommendation']}</p>"
    )
    return {"sections": sections, "html": html, "meta": {"mode": "template"}}


def generate_report_body(structured_input: dict[str, Any], template_code: str) -> dict[str, Any]:
    settings = get_settings()
    llm_result = generate_with_llm(structured_input, template_code)
    if llm_result:
        return llm_result

    if settings.report_llm_url and not settings.report_fallback_rules:
        raise RuntimeError("LLM configured but generation failed and fallback disabled")

    return _rules_body(structured_input, template_code)