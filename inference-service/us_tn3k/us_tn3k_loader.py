"""Weight paths and readiness — env only, no hardcoded D:\\ paths."""

from __future__ import annotations

import os
from pathlib import Path

from config import get_settings

NNUNET_FEATURES = [32, 64, 128, 256, 512, 512, 512]
MKUNET_FEATURES = [32, 64, 128, 256, 512]
PATCH_SIZE = (448, 384)  # W, H per TN3K app


def _root() -> Path | None:
    s = get_settings()
    raw = (s.us_tn3k_root_dir or os.environ.get("US_TN3K_ROOT_DIR") or "").strip()
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_dir() else None


def nnunet_weights_path() -> Path:
    s = get_settings()
    explicit = (s.us_tn3k_nnunet_weights or "").strip()
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"US_TN3K_NNUNET_WEIGHTS not found: {p}")
        return p
    root = _root()
    if not root:
        raise FileNotFoundError("Set US_TN3K_ROOT_DIR or US_TN3K_NNUNET_WEIGHTS")
    for rel in (
        "results/nnUNet/best_model.pth",
        "results/nnUNet/checkpoint.pth",
        "weights/nnunet_best.pth",
    ):
        cand = root / rel
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"nnUNet weights not under {root} (tried results/nnUNet/best_model.pth)")


def mkunet_weights_path() -> Path:
    s = get_settings()
    explicit = (s.us_tn3k_mkunet_weights or "").strip()
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"US_TN3K_MKUNET_WEIGHTS not found: {p}")
        return p
    root = _root()
    if not root:
        raise FileNotFoundError("Set US_TN3K_ROOT_DIR or US_TN3K_MKUNET_WEIGHTS")
    for rel in (
        "results/MKUNet/best_model.pth",
        "results/MKUNet/checkpoint.pth",
        "weights/mkunet_best.pth",
    ):
        cand = root / rel
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"MKUNet weights not under {root}")


def yolo_weights_path() -> Path | None:
    s = get_settings()
    explicit = (s.us_tn3k_yolo_weights or "").strip()
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    root = _root()
    if not root:
        return None
    for rel in (
        "runs/detect/yolov11/runs/train/weights/best.pt",
        "yolov11/weights/best.pt",
        "weights/yolov11_best.pt",
    ):
        cand = root / rel
        if cand.is_file():
            return cand
    return None


def weights_status(segmenter: str) -> dict:
    """segmenter: nnunet | mkunet | yolo"""
    out = {"segmenter": segmenter, "weights_ready": False, "path": None, "error": None}
    try:
        if segmenter == "nnunet":
            p = nnunet_weights_path()
        elif segmenter == "mkunet":
            p = mkunet_weights_path()
        elif segmenter == "yolo":
            p = yolo_weights_path()
            if p is None:
                out["error"] = "yolo weights optional — not configured"
                return out
        else:
            out["error"] = f"unknown segmenter {segmenter}"
            return out
        out["weights_ready"] = True
        out["path"] = str(p)
    except FileNotFoundError as e:
        out["error"] = str(e)
    return out