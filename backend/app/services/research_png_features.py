"""Pixel-level features from external PNG segmentation benchmark members."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def _resolve_image_path(payload: dict) -> Path | None:
    for key in ("image_abs", "image_path"):
        raw = payload.get(key)
        if not raw:
            continue
        p = Path(str(raw))
        if p.is_file():
            return p.resolve()
        root = Path(__file__).resolve().parents[3]
        candidate = (root / str(raw)).resolve()
        if candidate.is_file():
            return candidate
    return None


def _resolve_mask_path(payload: dict) -> Path | None:
    for key in ("mask_abs", "mask_path"):
        raw = payload.get(key)
        if not raw:
            continue
        p = Path(str(raw))
        if p.is_file():
            return p.resolve()
        root = Path(__file__).resolve().parents[3]
        candidate = (root / str(raw)).resolve()
        if candidate.is_file():
            return candidate
    return None


def extract_png_basic_features(study_uid: str, payload: dict, options: dict | None) -> dict[str, Any]:
    profile = (options or {}).get("profile") or "png_2d_basic"
    img_path = _resolve_image_path(payload)
    msk_path = _resolve_mask_path(payload)

    features: dict[str, float | int] = {
        "png_has_image": int(img_path is not None),
        "png_has_mask": int(msk_path is not None),
    }

    if img_path:
        with Image.open(img_path) as im:
            arr = np.array(im.convert("L"), dtype=np.float32)
        features["png_image_width"] = int(arr.shape[1])
        features["png_image_height"] = int(arr.shape[0])
        features["png_intensity_mean"] = float(arr.mean())
        features["png_intensity_std"] = float(arr.std())
        features["png_intensity_min"] = float(arr.min())
        features["png_intensity_max"] = float(arr.max())

    if msk_path:
        with Image.open(msk_path) as im:
            msk = np.array(im.convert("L")) > 127
        features["png_mask_area"] = int(msk.sum())
        features["png_mask_area_ratio"] = float(msk.mean())
        h, w = msk.shape
        yy, xx = np.mgrid[0:h, 0:w]
        if features["png_mask_area"] > 0:
            features["png_mask_centroid_x"] = float(xx[msk].mean() / max(w, 1))
            features["png_mask_centroid_y"] = float(yy[msk].mean() / max(h, 1))
        else:
            features["png_mask_centroid_x"] = 0.0
            features["png_mask_centroid_y"] = 0.0

    if img_path and msk_path:
        with Image.open(img_path) as im:
            img = np.array(im.convert("L"), dtype=np.float32)
        with Image.open(msk_path) as im:
            msk = np.array(im.convert("L")) > 127
        if img.shape == msk.shape and msk.any():
            roi = img[msk]
            features["png_roi_intensity_mean"] = float(roi.mean())
            features["png_roi_intensity_std"] = float(roi.std())
        else:
            features["png_roi_intensity_mean"] = 0.0
            features["png_roi_intensity_std"] = 0.0

    feature_names = sorted(features.keys())
    return {
        "schema": "medimg.research.features.v2",
        "study_instance_uid": study_uid,
        "profile": profile,
        "extractor": "png_basic_v1",
        "feature_names": feature_names,
        "samples": [
            {
                "study_instance_uid": study_uid,
                "features": features,
                "profile": profile,
                "extractor": "png_basic_v1",
            }
        ],
        "feature_count": len(feature_names),
        "sample_count": 1,
    }
