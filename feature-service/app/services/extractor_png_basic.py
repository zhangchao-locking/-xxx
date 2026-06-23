"""Basic 2D PNG image+mask feature extraction (no full PyRadiomics required)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.services.profiles import detect_profile


def platform_root() -> Path:
    return Path(os.getenv("PLATFORM_ROOT", Path(__file__).resolve().parents[3]))


def resolve_image_path(payload: dict[str, Any]) -> Path | None:
    for key in ("image_abs", "image_path"):
        raw = payload.get(key)
        if not raw:
            continue
        p = Path(str(raw))
        if p.is_file():
            return p.resolve()
        candidate = (platform_root() / str(raw)).resolve()
        if candidate.is_file():
            return candidate
    return None


def resolve_mask_path(payload: dict[str, Any]) -> Path | None:
    for key in ("mask_abs", "mask_path"):
        raw = payload.get(key)
        if not raw:
            continue
        p = Path(str(raw))
        if p.is_file():
            return p.resolve()
        candidate = (platform_root() / str(raw)).resolve()
        if candidate.is_file():
            return candidate
    return None


def _binary_mask(arr: np.ndarray) -> np.ndarray:
    if arr.dtype == bool:
        return arr
    return arr > 127 if arr.max() > 1 else arr > 0


def compute_png_basic_features(image: np.ndarray, mask: np.ndarray) -> dict[str, float | int]:
    if image.shape != mask.shape:
        raise ValueError(f"image/mask shape mismatch: {image.shape} vs {mask.shape}")
    fg = _binary_mask(mask)
    h, w = fg.shape
    fg_count = int(fg.sum())
    total = int(h * w)
    features: dict[str, float | int] = {
        "png_image_width": w,
        "png_image_height": h,
        "png_mask_foreground_pixels": fg_count,
        "png_mask_foreground_ratio": float(fg_count / total) if total else 0.0,
    }
    if fg_count == 0:
        features["png_mask_empty"] = 1
        return features

    ys, xs = np.where(fg)
    features["png_bbox_width"] = int(xs.max() - xs.min() + 1)
    features["png_bbox_height"] = int(ys.max() - ys.min() + 1)
    features["png_bbox_aspect_ratio"] = float(features["png_bbox_width"] / max(1, features["png_bbox_height"]))

    roi = image.astype(np.float64)
    roi_vals = roi[fg]
    features["png_roi_mean_intensity"] = float(np.mean(roi_vals))
    features["png_roi_std_intensity"] = float(np.std(roi_vals))
    bg = roi[~fg]
    if bg.size:
        features["png_bg_mean_intensity"] = float(np.mean(bg))
        features["png_roi_bg_contrast"] = float(features["png_roi_mean_intensity"] - features["png_bg_mean_intensity"])

    # Connected components on downsampled mask (faster, approximate)
    step = max(1, min(h, w) // 128)
    small = fg[::step, ::step]
    sh, sw = small.shape
    visited = np.zeros_like(small, dtype=bool)
    n_cc = 0
    largest = 0
    for y in range(sh):
        for x in range(sw):
            if not small[y, x] or visited[y, x]:
                continue
            n_cc += 1
            stack = [(y, x)]
            size = 0
            while stack:
                cy, cx = stack.pop()
                if cy < 0 or cy >= sh or cx < 0 or cx >= sw or visited[cy, cx] or not small[cy, cx]:
                    continue
                visited[cy, cx] = True
                size += 1
                stack.extend([(cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)])
            largest = max(largest, size * (step * step))
    features["png_connected_components"] = int(n_cc)
    features["png_largest_component_pixels"] = int(largest)

    return features


def extract_png_basic_features(
    study_uid: str,
    payload: dict[str, Any],
    options: dict[str, Any] | None,
) -> dict[str, Any] | None:
    img_path = resolve_image_path(payload)
    msk_path = resolve_mask_path(payload)
    if not img_path or not msk_path:
        return None

    with Image.open(img_path) as im:
        image = np.array(im.convert("L"))
    with Image.open(msk_path) as mk:
        mask = np.array(mk.convert("L"))

    features = compute_png_basic_features(image, mask)
    profile = detect_profile(payload, options or {})
    if profile == "ct_mr_3d_standard" and str(payload.get("modality", "")).upper().startswith("PNG"):
        profile = "png_2d_basic"

    feature_names = sorted(features.keys())
    sample = {
        "study_instance_uid": study_uid,
        "features": features,
        "profile": profile,
        "extractor": "png_basic",
    }
    return {
        "schema": "medimg.research.features.v2",
        "study_instance_uid": study_uid,
        "profile": profile,
        "extractor": "png_basic",
        "feature_names": feature_names,
        "samples": [sample],
        "feature_count": len(feature_names),
        "sample_count": 1,
    }
