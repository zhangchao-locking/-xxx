"""Run TN3K on a PIL image — platform contract output."""

from __future__ import annotations

import logging
from typing import Any

import torch
from PIL import Image

from us_tn3k.us_tn3k_loader import mkunet_weights_path, nnunet_weights_path, yolo_weights_path
from us_tn3k.us_tn3k_pipeline import (
    build_report_summary,
    extract_nodule_metrics,
    mask_to_contours_overlay,
    preprocess_image,
    run_yolo_optional,
    segment_tensor,
    load_segmentation_model,
)

logger = logging.getLogger(__name__)

SEGMENTER_BY_MODEL = {
    "us_thyroid_tn3k_nnunet": "nnunet",
    "us_thyroid_tn3k_mkunet": "mkunet",
}


def run_on_image(image: Image.Image, model_type: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
    opts = options or {}
    segmenter = SEGMENTER_BY_MODEL.get(model_type)
    if not segmenter:
        raise ValueError(f"Unknown US TN3K model_type: {model_type}")

    if segmenter == "nnunet":
        wpath = nnunet_weights_path()
    else:
        wpath = mkunet_weights_path()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = load_segmentation_model(segmenter, str(wpath), device)

    rgb = image.convert("RGB")
    tensor, resized = preprocess_image(rgb)
    mask = segment_tensor(model, tensor, device)

    yolo_p = yolo_weights_path()
    use_yolo = opts.get("use_yolo", True)
    detections = run_yolo_optional(rgb, str(yolo_p) if yolo_p and use_yolo else None)

    metrics = extract_nodule_metrics(mask, len(detections), segmenter)
    metrics["model_type"] = model_type
    metrics["modality"] = "US"
    metrics["body_part"] = "THYROID"
    metrics["runner_mode"] = "real"
    metrics["weights_ready"] = True
    metrics["source"] = "us_tn3k"

    report_summary = build_report_summary(metrics, model_type, detections)
    detector_summary = {"count": len(detections), "items": detections[:20]}
    metrics["report_summary"] = report_summary
    metrics["detector_summary"] = detector_summary
    regions = mask_to_contours_overlay(mask)

    study_uid = opts.get("study_instance_uid", "")
    series_uid = opts.get("series_instance_uid", "")

    overlay = {
        "type": "Segmentation",
        "schema": "medimg.annotation.v2.us2d",
        "modality": "US",
        "study_instance_uid": study_uid,
        "series_instance_uid": series_uid,
        "frame_size": list(resized.size),
        "segments": [
            {
                "id": 1,
                "label": "thyroid_nodule",
                "color": [255, 80, 80, 160],
                "statistics": {
                    "area_mm2": metrics.get("area_mm2"),
                    "max_diameter_mm": metrics.get("max_diameter_mm"),
                },
            }
        ],
        "regions": regions,
    }

    objects = [{"kind": "detection", **d} for d in detections]

    return {
        "mask": {
            "format": "us2d_mask_v1",
            "width": resized.size[0],
            "height": resized.size[1],
            "encoding": "rle_optional",
            "foreground_pixels": int(mask.sum()),
            "study_instance_uid": study_uid,
            "series_instance_uid": series_uid,
            "model_type": model_type,
        },
        "overlay": overlay,
        "metrics": metrics,
        "display_hints": {
            "modality": "US",
            "body_part": "THYROID",
            "overlay_mode": "workbench_2d",
            "supports_dicom_seg": False,
            "reference_series_uid": series_uid,
            "message": "2D US native overlay — view image in workbench US viewer; contours in annotation payload.",
        },
        "objects": objects,
        "report_summary": report_summary,
        "detector_summary": {"count": len(detections), "items": detections[:20]},
    }