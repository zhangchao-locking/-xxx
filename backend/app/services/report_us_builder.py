"""US thyroid report snippets from structured_input (TN3K metrics / report_summary)."""

from __future__ import annotations

from typing import Any


def is_us_study(structured_input: dict[str, Any]) -> bool:
    study = structured_input.get("study") or {}
    mods = str(study.get("modalities") or "").upper()
    if "US" in mods:
        return True
    for m in structured_input.get("lesion_metrics") or []:
        if isinstance(m, dict) and (m.get("modality") == "US" or str(m.get("model_type", "")).startswith("us_")):
            return True
    rs = structured_input.get("report_summary")
    return isinstance(rs, dict) and rs.get("modality") == "US"


def build_us_findings_block(structured_input: dict[str, Any]) -> str:
    lines: list[str] = ["【甲状腺超声·影像所见】（TN3K 样板辅助草稿）"]
    rs = structured_input.get("report_summary") or {}
    det = structured_input.get("detector_summary") or {}

    if rs:
        if rs.get("nodule_detected"):
            lines.append(
                f"甲状腺区域见结节样回声区；面积约 {rs.get('nodule_size_mm2', '—')} mm²，"
                f"最大径约 {rs.get('max_diameter_mm', '—')} mm。"
            )
            lines.append(f"形态：{rs.get('morphology', '—')}")
            lines.append(f"风险提示（规则）：{rs.get('risk_hint', '—')}")
        else:
            lines.append("本次 AI 分割未检出明确结节区域（或检测框为空），请结合原始超声判读。")
        lines.append(f"模型：{rs.get('model_type', '—')}")

    if isinstance(det, dict) and det.get("count"):
        lines.append(f"YOLO 检测框数量：{det.get('count')}")

    for i, m in enumerate(structured_input.get("lesion_metrics") or [], 1):
        if not isinstance(m, dict):
            continue
        if m.get("modality") != "US" and not str(m.get("model_type", "")).startswith("us_"):
            continue
        lines.append(
            f"量化 {i}：面积 {m.get('area_mm2', '—')} mm²，周长 {m.get('perimeter_mm', '—')} mm，"
            f"最大径 {m.get('max_diameter_mm', '—')} mm，圆度 {m.get('circularity', '—')}，"
            f"长宽比 {m.get('aspect_ratio', '—')}。"
        )

    lines.append("【说明】合成/演示样本或 AI 自动分析，须经超声医师复核，非最终诊断。")
    return "\n".join(lines)


def build_us_impression_line(structured_input: dict[str, Any]) -> str:
    rs = structured_input.get("report_summary") or {}
    if rs.get("nodule_detected"):
        return (
            f"【超声草稿】甲状腺结节样病灶（AI）；{rs.get('risk_hint', '')} "
            "建议结合 TI-RADS 与临床随访，本稿非正式报告。"
        )
    return "【超声草稿】未见 AI 明确结节分割，请结合原始图像与临床。"