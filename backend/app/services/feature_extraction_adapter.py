"""Feature extraction: HTTP service when configured, structured fallback otherwise."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings


class FeatureExtractionError(Exception):
    def __init__(self, message: str, *, error_kind: str = "service_unavailable"):
        super().__init__(message)
        self.error_kind = error_kind


def _structured_fallback(study_uid: str, anonymized_payload: dict, options: dict | None) -> dict[str, Any]:
    features: dict[str, float | int | str | None] = {}
    for block_name in ("annotation_metrics", "ai_metrics", "quantification_metrics"):
        blocks = anonymized_payload.get(block_name) or []
        if isinstance(blocks, dict):
            blocks = [blocks]
        for idx, block in enumerate(blocks):
            if not isinstance(block, dict):
                continue
            for k, v in block.items():
                if isinstance(v, (int, float, str)) or v is None:
                    key = f"{block_name}_{idx}_{k}" if idx else f"{block_name}_{k}"
                    features[key] = v
    if not features:
        features["placeholder_sample"] = 1
    profile = (options or {}).get("profile") or "ct_mr_3d_standard"
    feature_names = sorted(features.keys())
    return {
        "schema": "medimg.research.features.v2",
        "study_instance_uid": study_uid,
        "profile": profile,
        "extractor": "structured_fallback",
        "feature_names": feature_names,
        "samples": [
            {
                "study_instance_uid": study_uid,
                "features": features,
                "profile": profile,
                "extractor": "structured_fallback",
            }
        ],
        "feature_count": len(feature_names),
        "sample_count": 1,
    }


def _classify_http_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if "connect" in msg or "refused" in msg or "unreachable" in msg:
        return "service_unavailable"
    if "timeout" in msg:
        return "timeout"
    return "invalid_response"


def run_feature_extraction(study_uid: str, anonymized_payload: dict, options: dict | None) -> dict:
    profile = (options or {}).get("profile") or ""
    if profile in ("png_2d_basic", "png_basic"):
        from app.services.research_png_features import extract_png_basic_features

        return extract_png_basic_features(study_uid, anonymized_payload, options)

    settings = get_settings()
    if settings.feature_extraction_service_url:
        url = settings.feature_extraction_service_url.rstrip("/") + "/v1/extract"
        body = {"study_instance_uid": study_uid, "payload": anonymized_payload, "options": options or {}}
        try:
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(url, json=body)
                resp.raise_for_status()
                data = resp.json()
                if not data.get("feature_names"):
                    raise FeatureExtractionError("empty feature matrix", error_kind="invalid_response")
                return data
        except FeatureExtractionError:
            raise
        except Exception as exc:
            if not settings.feature_extraction_fallback_stub:
                raise FeatureExtractionError(str(exc), error_kind=_classify_http_error(exc)) from exc
    return _structured_fallback(study_uid, anonymized_payload, options)
