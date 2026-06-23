"""Onboarding demo models — contract-compliant stub when weights missing."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from registry import RegistryEntry

if TYPE_CHECKING:
    from orthanc_client import OrthancClient


def _model_dir_ok(entry: RegistryEntry, raw: dict) -> tuple[bool, str | None]:
    model_dir = raw.get("model_dir") or os.environ.get(f"DEMO_MODEL_DIR_{entry.model_type.upper()}")
    if not model_dir:
        return False, None
    p = Path(str(model_dir))
    if p.is_dir():
        return True, str(p)
    return False, str(model_dir)


def run_demo_segment(
    entry: RegistryEntry,
    orthanc: "OrthancClient",
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None,
    *,
    registry_row: dict | None = None,
) -> dict[str, Any]:
    """
    Standard onboarding runner: validates registry metadata, returns unified overlay/metrics.
    Uses deterministic demo geometry — not clinical inference.
    """
    raw = registry_row or {}
    labels = raw.get("labels") or ["demo_lesion"]
    body_part = raw.get("body_part") or "unspecified"
    task_type = raw.get("task_type") or "segmentation"
    weights_ok, model_dir = _model_dir_ok(entry, raw)

    label = str(labels[0]) if labels else "demo_lesion"
    overlay = {
        "type": "Segmentation",
        "schema": "medimg.annotation.v1",
        "study_instance_uid": study_instance_uid,
        "series_instance_uid": series_instance_uid,
        "segments": [
            {
                "id": 1,
                "label": label,
                "color": [0, 200, 255, 140],
                "statistics": {"volume_mm3": 512.0, "max_diameter_mm": 8.2},
            }
        ],
    }
    metrics: dict[str, Any] = {
        "volume_mm3": 512.0,
        "max_diameter_mm": 8.2,
        "model_type": model_type,
        "source": f"demo_{entry.engine}",
        "segment_count": 1,
        "body_part": body_part,
        "task_type": task_type,
        "labels": labels,
        "weights_loaded": weights_ok,
        "model_dir": model_dir,
    }
    if not weights_ok:
        metrics["onboarding_note"] = (
            "真实权重未配置：设置 registry model_dir 或环境变量 "
            f"DEMO_MODEL_DIR_{model_type.upper()} 后替换本 demo runner。"
        )

    display_hints = {
        "viewer_note": f"Demo 专科模型 {model_type}（{entry.modality}）",
        "hud_recommended": True,
    }
    if series_instance_uid:
        display_hints["reference_series_uid"] = series_instance_uid

    _ = orthanc  # same signature as production adapters

    return {
        "mask": {
            "format": "demo_v1",
            "study_instance_uid": study_instance_uid,
            "model_type": model_type,
            "voxel_count": 4096,
        },
        "overlay": overlay,
        "metrics": metrics,
        "display_hints": display_hints,
    }