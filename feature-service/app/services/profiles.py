"""Extraction profiles for CT/MR 3D and US 2D."""

from typing import Any


def detect_profile(payload: dict[str, Any], options: dict[str, Any]) -> str:
    if options.get("profile"):
        return str(options["profile"])
    modality = str(payload.get("modality") or payload.get("primary_modality") or "").upper()
    if modality.startswith("PNG") or payload.get("image_path") or payload.get("image_abs"):
        return "png_2d_basic"
    if modality == "US":
        return "us_2d_standard"
    return "ct_mr_3d_standard"
