"""Preprocess / infer / postprocess / metrics — no Streamlit, no random weights."""

from __future__ import annotations

import logging
from typing import Any

import cv2
import numpy as np
import torch
from PIL import Image, ImageFilter

from us_tn3k.us_tn3k_loader import MKUNET_FEATURES, NNUNET_FEATURES, PATCH_SIZE

logger = logging.getLogger(__name__)

# ~0.1 mm/px demo calibration for TN3K resized frames (documented as synthetic)
PIXEL_SPACING_MM = 0.1


def preprocess_image(image: Image.Image) -> tuple[torch.Tensor, Image.Image]:
    """Returns (1,1,H,W) tensor and resized grayscale PIL for overlay."""
    w, h = PATCH_SIZE
    gray = image.convert("L")
    resized = gray.resize((w, h), Image.BILINEAR)
    arr = np.array(resized, dtype=np.float32)
    t = torch.from_numpy(arr).unsqueeze(0).unsqueeze(0)
    mean = t.mean()
    std = t.std()
    t = (t - mean) / (std + 1e-8)
    return t, resized


def segment_tensor(model: torch.nn.Module, image_tensor: torch.Tensor, device: torch.device) -> np.ndarray:
    model.eval()
    with torch.no_grad():
        out = model(image_tensor.to(device))
        pred = torch.argmax(out, dim=1).squeeze().cpu().numpy()
    return (pred > 0).astype(np.uint8)


def _edge_mask(mask: np.ndarray) -> np.ndarray:
    mask_img = Image.fromarray((mask * 255).astype(np.uint8))
    edges = np.array(mask_img.filter(ImageFilter.FIND_EDGES))
    return (edges > 50).astype(np.uint8)


def extract_nodule_metrics(mask: np.ndarray, detector_count: int, segmenter: str) -> dict[str, Any]:
    area_px = int(mask.sum())
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    perimeter_px = 0
    max_diameter_px = 0.0
    if contours:
        c = max(contours, key=cv2.contourArea)
        perimeter_px = int(cv2.arcLength(c, True))
        if len(c) >= 5:
            (_, _), (w, h), _ = cv2.minAreaRect(c)
            max_diameter_px = float(max(w, h))
        else:
            max_diameter_px = float(np.sqrt(area_px / max(np.pi, 1e-6)) * 2)

    area_mm2 = area_px * (PIXEL_SPACING_MM**2)
    perimeter_mm = perimeter_px * PIXEL_SPACING_MM
    max_diameter_mm = max_diameter_px * PIXEL_SPACING_MM
    aspect_ratio = 1.0
    circularity = 0.0
    if perimeter_px > 0:
        circularity = float(4 * np.pi * area_px / (perimeter_px**2 + 1e-8))
    if contours:
        c = max(contours, key=cv2.contourArea)
        x, y, bw, bh = cv2.boundingRect(c)
        aspect_ratio = float(max(bw, bh) / (min(bw, bh) + 1e-8))

    return {
        "area_pixels": area_px,
        "area_mm2": round(area_mm2, 2),
        "perimeter_pixels": perimeter_px,
        "perimeter_mm": round(perimeter_mm, 2),
        "max_diameter_mm": round(max_diameter_mm, 2),
        "aspect_ratio": round(aspect_ratio, 3),
        "circularity": round(circularity, 3),
        "detector_count": detector_count,
        "segmenter": segmenter,
        "pixel_spacing_mm_assumed": PIXEL_SPACING_MM,
    }


def build_report_summary(metrics: dict[str, Any], model_type: str, detections: list[dict]) -> dict[str, Any]:
    nodule_detected = metrics.get("area_pixels", 0) > 0 or len(detections) > 0
    edge_note = "边缘较规则" if metrics.get("circularity", 0) > 0.6 else "边缘欠规则，请结合灰阶与血流评估"
    risk = "低风险倾向（演示规则）" if metrics.get("max_diameter_mm", 0) < 10 else "建议专科随访（演示规则）"
    return {
        "modality": "US",
        "body_part": "THYROID",
        "model_type": model_type,
        "nodule_detected": nodule_detected,
        "nodule_size_mm2": metrics.get("area_mm2"),
        "max_diameter_mm": metrics.get("max_diameter_mm"),
        "morphology": f"长宽比约 {metrics.get('aspect_ratio')}；{edge_note}",
        "detector_count": metrics.get("detector_count", 0),
        "risk_hint": risk,
        "disclaimer": "TN3K 演示样板摘要，非最终诊断。",
    }


def mask_to_contours_overlay(mask: np.ndarray) -> list[dict[str, Any]]:
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions = []
    for idx, c in enumerate(contours[:8]):
        pts = c.reshape(-1, 2).tolist()
        if len(pts) < 3:
            continue
        regions.append(
            {
                "id": idx + 1,
                "label": "thyroid_nodule",
                "type": "polygon",
                "points": pts,
            }
        )
    return regions


def run_yolo_optional(image_rgb: Image.Image, yolo_path: str | None) -> list[dict[str, Any]]:
    if not yolo_path:
        return []
    try:
        from ultralytics import YOLO

        model = YOLO(yolo_path)
        results = model.predict(image_rgb, conf=0.25, verbose=False)
        detections = []
        if results and results[0].boxes is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy()
            confs = results[0].boxes.conf.cpu().numpy()
            for box, conf in zip(boxes, confs):
                x1, y1, x2, y2 = box
                detections.append(
                    {
                        "bbox": [int(x1), int(y1), int(x2), int(y2)],
                        "confidence": float(conf),
                        "label": "nodule",
                    }
                )
        return detections
    except Exception as e:
        logger.warning("YOLO skipped: %s", e)
        return []


def load_segmentation_model(segmenter: str, weights_path: str, device: torch.device) -> torch.nn.Module:
    from us_tn3k.models.mk_unet import MKUNet
    from us_tn3k.models.nnunet import PlainUNet

    if segmenter == "mkunet":
        model = MKUNet(in_channels=1, out_channels=2, features=MKUNET_FEATURES)
    else:
        model = PlainUNet(in_channels=1, out_channels=2, features=NNUNET_FEATURES)
    state = torch.load(weights_path, map_location=device, weights_only=False)
    model.load_state_dict(state)
    model.to(device)
    model.eval()
    return model