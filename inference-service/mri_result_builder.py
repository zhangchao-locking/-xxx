"""Build CT-isomorphic inference response from MRI NIfTI mask outputs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import nibabel as nib
import numpy as np

from display_hints import attach_display_hints

# BraTS-style labels (when label NIfTI used for MV validation)
BRATS_LABELS = {
    1: ("necrotic_core", [128, 0, 0, 128]),
    2: ("edema", [0, 200, 0, 128]),
    4: ("enhancing_tumor", [255, 0, 0, 128]),
}

FLAIR_HIGH_SIGNAL = ("flair_hyperintensity", [255, 128, 0, 128])


def build_mri_response(
    output_dir: Path,
    *,
    study_instance_uid: str,
    series_instance_uid: Optional[str],
    model_type: str,
    source: str,
    engine: str,
    input_nifti_path: Optional[str] = None,
    validation_phase: str = "mv_nifti",
    inference_method: str = "",
    extra_metrics: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    segments: list[dict] = []
    total_volume = 0.0
    max_diameter = 0.0
    artifacts: list[str] = []

    for seg_path in sorted(output_dir.glob("*.nii.gz")):
        label_name = seg_path.stem.replace(".nii", "")
        try:
            img = nib.load(str(seg_path))
            data = img.get_fdata()
            zooms = img.header.get_zooms()[:3]
            voxel_mm3 = float(np.prod(zooms)) if len(zooms) >= 3 else 1.0
            voxel_count = int(np.count_nonzero(data))
            if voxel_count == 0:
                continue
            volume_mm3 = float(voxel_count * voxel_mm3)
            diameter_mm = float(np.cbrt(max(voxel_count, 1)) * np.mean(zooms))
            color = [128, 128, 128, 128]
            for _id, (name, c) in BRATS_LABELS.items():
                if label_name == name or str(_id) in label_name:
                    label_name = name
                    color = c
                    break
            if label_name == "flair_hyperintensity":
                color = FLAIR_HIGH_SIGNAL[1]
            seg_id = len(segments) + 1
            segments.append(
                {
                    "id": seg_id,
                    "label": label_name,
                    "color": color,
                    "statistics": {
                        "volume_mm3": round(volume_mm3, 2),
                        "max_diameter_mm": round(diameter_mm, 2),
                    },
                }
            )
            total_volume += volume_mm3
            max_diameter = max(max_diameter, diameter_mm)
            artifacts.append(seg_path.name)
        except Exception:
            continue

    if not segments:
        segments.append(
            {
                "id": 1,
                "label": "empty_mask",
                "color": [128, 128, 128, 128],
                "statistics": {"volume_mm3": 0.0, "max_diameter_mm": 0.0},
            }
        )

    metrics: dict[str, Any] = {
        "volume_mm3": round(total_volume, 2),
        "max_diameter_mm": round(max_diameter, 2),
        "mean_hu": 0.0,
        "model_type": model_type,
        "source": source,
        "modality": "MR",
        "segment_count": len(segments),
        "engine": engine,
        "validation_phase": validation_phase,
        "inference_method": inference_method,
        "dicom_seg_uploaded": False,
    }
    if extra_metrics:
        metrics.update(extra_metrics)

    mask: dict[str, Any] = {
        "format": "mri_nifti_v1",
        "study_instance_uid": study_instance_uid,
        "series_instance_uid": series_instance_uid,
        "model_type": model_type,
        "artifact_dir": str(output_dir),
        "artifacts": artifacts,
    }
    if input_nifti_path:
        mask["input_nifti"] = input_nifti_path

    result = {
        "mask": mask,
        "overlay": {
            "type": "Segmentation",
            "schema": "medimg.annotation.v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "segments": segments,
        },
        "metrics": metrics,
    }
    attach_display_hints(result, study_instance_uid, series_instance_uid)
    hints = result.get("display_hints") or {}
    if isinstance(hints, dict):
        hints["validation_phase"] = validation_phase
        hints["dicom_seg_available"] = False
        hints["viewer_note"] = (
            "MV 阶段：NIfTI 验证结果；请用 HUD/JSON 查看。"
            " PV 阶段将接入 Orthanc DICOM SEG + OHIF。"
        )
        hints["hud_recommended"] = True
        result["display_hints"] = hints
    return result