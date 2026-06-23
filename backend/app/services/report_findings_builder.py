"""Build findings text blocks from structured_input — revision vs AI aware."""

from __future__ import annotations

from typing import Any


def annotation_basis_note(structured_input: dict[str, Any]) -> str:
    sources = structured_input.get("annotation_sources") or []
    primary = structured_input.get("primary_annotation_source")
    if structured_input.get("has_imported_annotation"):
        return "本报告标注依据：LabelStudio/外部导入修订版（imported），优先于纯 AI 自动分割。"
    if structured_input.get("has_ai_corrected_annotation"):
        return "本报告标注依据：AI 修正版（ai_corrected）。"
    if structured_input.get("has_manual_annotation") and "ai" not in sources:
        return "本报告标注依据：人工标注版本。"
    if primary == "ai" or (sources == ["ai"]):
        return "本报告标注依据：纯 AI 自动分割结果（未经人工/外部修订）。"
    if structured_input.get("is_revision_based"):
        return f"本报告标注依据：修订标注（来源：{', '.join(sources) or '—'}）。"
    return "本报告标注依据：未绑定标注或仅含量化指标。"


def build_findings_lines(structured_input: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    lines.append(f"【标注层级】{annotation_basis_note(structured_input)}")

    ann_sum = structured_input.get("annotation_summary")
    if isinstance(ann_sum, dict) and ann_sum.get("version_count"):
        lines.append(
            f"标注汇总：{ann_sum.get('version_count')} 个版本参与；"
            f"区域 {ann_sum.get('total_region_count', 0)}；"
            f"分割段 {ann_sum.get('total_segment_count', 0)}；"
            f"标签：{', '.join(ann_sum.get('distinct_labels') or []) or '—'}。"
        )
        by_src = ann_sum.get("by_source")
        if isinstance(by_src, dict) and by_src:
            lines.append(f"按来源计数：{by_src}")

    for v in structured_input.get("annotation_versions") or []:
        if not isinstance(v, dict):
            continue
        src = v.get("source")
        src_tag = {
            "imported": "外部导入修订",
            "ai_corrected": "AI 修正",
            "manual": "人工",
            "ai": "AI 自动",
        }.get(str(src), str(src))
        s = v.get("summary") or {}
        lines.append(
            f"- 版本 #{v.get('annotation_version_id')}（{src_tag} v{v.get('version_number')}）："
            f"regions={s.get('region_count', 0)}, segments={s.get('segment_count', 0)}, "
            f"labels={', '.join(s.get('labels') or []) or '—'}"
        )
        for item in (s.get("lesion_items") or [])[:8]:
            lines.append(f"    · {item.get('kind')}: {item.get('label') or '—'}")

    metrics = structured_input.get("lesion_metrics") or []
    for i, m in enumerate(metrics, 1):
        if not isinstance(m, dict):
            continue
        vol = m.get("volume_mm3", "—")
        dia = m.get("max_diameter_mm", "—")
        lines.append(f"量化指标 {i}：体积约 {vol} mm³，最大径约 {dia} mm。")

    if len(lines) == 1 and not metrics:
        lines.append("未见可用标注摘要或量化数据；请结合原始影像判读。")

    return lines


def build_impression_line(structured_input: dict[str, Any]) -> str:
    """Template impression — clearly different for pure AI vs revision."""
    if structured_input.get("has_imported_annotation"):
        return (
            "【修订版草稿·外部导入】结论应主要依据 imported 标注摘要与量化指标；"
            "较纯 AI 自动分割更具人工修订信息，须经医师复核，非最终诊断。"
        )
    if structured_input.get("has_ai_corrected_annotation"):
        return (
            "【修订版草稿·AI 修正】结论基于 ai_corrected 标注层，请医师核对修正区域与原始 AI 差异。"
        )
    if structured_input.get("has_manual_annotation") and not structured_input.get("has_ai_annotation"):
        return "【人工标注草稿】结论依据人工勾画摘要，请医师复核。"
    if structured_input.get("primary_annotation_source") == "ai" or (
        structured_input.get("annotation_sources") == ["ai"]
    ):
        return (
            "【纯 AI 草稿】结论仅依据自动分割量化与标签，未经 LabelStudio/人工修订；"
            "若存在修订版标注，建议重新生成报告后再下结论。"
        )
    if structured_input.get("is_revision_based"):
        return "【修订标注草稿】请医师结合影像与修订摘要综合判断。"
    return "请结合临床与影像综合判断。【模板辅助草稿，非最终诊断】"


def build_findings_block(structured_input: dict[str, Any]) -> str:
    """Single findings string with section headers for template/LLM parity."""
    lines = build_findings_lines(structured_input)
    imported = structured_input.get("has_imported_annotation")
    ai_only = structured_input.get("primary_annotation_source") == "ai" and not structured_input.get(
        "is_revision_based"
    )
    header = "【影像所见】"
    if imported:
        header = "【影像所见·基于修订/imported 标注】"
    elif ai_only:
        header = "【影像所见·基于纯 AI 自动分割】"
    return header + "\n" + "\n".join(lines)