"""Feature extraction — structured fallback; optional PyRadiomics when installed."""

from __future__ import annotations

from typing import Any

from app.services.profiles import detect_profile


def _flatten_metrics(payload: dict[str, Any], prefix: str = "") -> dict[str, float | int | str | None]:
    out: dict[str, float | int | str | None] = {}
    for block_name in ("annotation_metrics", "ai_metrics", "quantification_metrics"):
        blocks = payload.get(block_name) or []
        if isinstance(blocks, dict):
            blocks = [blocks]
        for idx, block in enumerate(blocks):
            if not isinstance(block, dict):
                continue
            for k, v in block.items():
                if isinstance(v, (int, float, str)) or v is None:
                    key = f"{prefix}{block_name}_{idx}_{k}" if idx else f"{prefix}{block_name}_{k}"
                    out[key] = v
    metrics = payload.get("metrics")
    if isinstance(metrics, dict):
        for k, v in metrics.items():
            if isinstance(v, (int, float, str)) or v is None:
                out[f"metrics_{k}"] = v
    return out


def extract_features(study_uid: str, payload: dict[str, Any], options: dict[str, Any] | None) -> dict[str, Any]:
    opts = options or {}

    from app.services.extractor_png_basic import extract_png_basic_features

    png_result = extract_png_basic_features(study_uid, payload, opts)
    if png_result is not None:
        structured = _flatten_metrics(payload)
        if structured:
            merged = dict(png_result["samples"][0]["features"])
            merged.update(structured)
            feature_names = sorted(merged.keys())
            png_result["samples"][0]["features"] = merged
            png_result["feature_names"] = feature_names
            png_result["feature_count"] = len(feature_names)
            png_result["extractor"] = "png_basic+structured_metrics"
            png_result["samples"][0]["extractor"] = "png_basic+structured_metrics"
        return png_result

    profile = detect_profile(payload, opts)
    features = _flatten_metrics(payload)

    if not features:
        features = {
            "sample_modality": str(payload.get("modality") or "unknown"),
            "region_count": len(payload.get("regions") or []) if isinstance(payload.get("regions"), list) else 0,
        }

    try:
        import pyradiomics  # noqa: F401

        if opts.get("use_pyradiomics", True):
            # Full PyRadiomics path requires image/mask paths in payload — v1 uses structured metrics only.
            pass
    except ImportError:
        pass

    feature_names = sorted(features.keys())
    sample = {
        "study_instance_uid": study_uid,
        "features": features,
        "profile": profile,
        "extractor": "structured_metrics",
    }
    return {
        "schema": "medimg.research.features.v2",
        "study_instance_uid": study_uid,
        "profile": profile,
        "extractor": "structured_metrics",
        "feature_names": feature_names,
        "samples": [sample],
        "feature_count": len(feature_names),
        "sample_count": 1,
    }
