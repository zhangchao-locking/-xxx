"""Post-segmentation quantitative analysis (rule-based v1)."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.quantification_result import QuantificationResult


def compute_from_segmentation(
    overlay: dict[str, Any],
    metrics: dict[str, Any],
    *,
    model_type: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Derive structured quant metrics from AI segmentation output."""
    out_metrics: dict[str, Any] = {
        "schema": "medimg.quant.v1",
        "model_type": model_type,
        "profile": "ct_organ_v1",
    }
    regions: list[dict[str, Any]] = []

    if isinstance(metrics, dict):
        for key in (
            "volume_mm3",
            "max_diameter_mm",
            "mean_hu",
            "segment_count",
            "model_type",
            "source",
        ):
            if key in metrics:
                out_metrics[key] = metrics[key]

    segments = overlay.get("segments") if isinstance(overlay, dict) else None
    if isinstance(segments, list):
        total_vol = 0.0
        for idx, seg in enumerate(segments):
            if not isinstance(seg, dict):
                continue
            stats = seg.get("statistics") if isinstance(seg.get("statistics"), dict) else {}
            vol = stats.get("volume_mm3")
            if isinstance(vol, (int, float)):
                total_vol += float(vol)
            regions.append(
                {
                    "id": seg.get("id", idx + 1),
                    "label": seg.get("label") or seg.get("name") or f"segment_{idx + 1}",
                    "volume_mm3": vol,
                    "max_diameter_mm": stats.get("max_diameter_mm"),
                    "mean_hu": stats.get("mean_hu"),
                }
            )
        if total_vol > 0:
            out_metrics["total_volume_mm3"] = round(total_vol, 2)
        out_metrics["region_count"] = len(regions)

    return out_metrics, regions


def save_quantification(
    db: Session,
    *,
    task_id: int,
    annotation_version_id: int,
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    overlay: dict[str, Any],
    metrics: dict[str, Any],
) -> QuantificationResult:
    q_metrics, regions = compute_from_segmentation(overlay, metrics, model_type=model_type)
    row = QuantificationResult(
        task_id=task_id,
        annotation_version_id=annotation_version_id,
        study_instance_uid=study_instance_uid,
        series_instance_uid=series_instance_uid,
        model_type=model_type,
        profile=str(q_metrics.get("profile") or "ct_organ_v1"),
        metrics_json=json.dumps(q_metrics, ensure_ascii=False),
        regions_json=json.dumps(regions, ensure_ascii=False),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_latest(
    db: Session,
    study_instance_uid: str,
    series_instance_uid: str | None = None,
) -> QuantificationResult | None:
    q = select(QuantificationResult).where(
        QuantificationResult.study_instance_uid == study_instance_uid,
    )
    if series_instance_uid:
        q = q.where(QuantificationResult.series_instance_uid == series_instance_uid)
    q = q.order_by(QuantificationResult.id.desc()).limit(1)
    return db.scalars(q).first()


def get_by_task(db: Session, task_id: int) -> QuantificationResult | None:
    return db.scalars(
        select(QuantificationResult)
        .where(QuantificationResult.task_id == task_id)
        .order_by(QuantificationResult.id.desc())
        .limit(1)
    ).first()
