"""Optional display_hints on inference response — OHIF SEG navigation (P0 draft)."""

from __future__ import annotations

from typing import Any


def attach_display_hints(
    result: dict[str, Any],
    study_instance_uid: str,
    reference_series_uid: str | None,
) -> None:
    mask = result.get("mask") if isinstance(result.get("mask"), dict) else {}
    dicom_seg = mask.get("dicom_seg") if isinstance(mask, dict) else None
    seg_uid = None
    if isinstance(dicom_seg, dict):
        seg_uid = dicom_seg.get("series_instance_uid")
    metrics = result.get("metrics") if isinstance(result.get("metrics"), dict) else {}
    modality = metrics.get("modality", "CT")
    hints: dict[str, Any] = {
        "study_instance_uid": study_instance_uid,
        "reference_series_uid": reference_series_uid,
        "seg_series_uid": seg_uid,
        "preferred_reference_modality": modality,
        "viewer_note": "请在 OHIF 左侧选择 Modality=SEG 的系列查看 AI 分割",
    }
    result["display_hints"] = hints