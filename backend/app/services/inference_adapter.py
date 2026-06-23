"""Segmentation inference: HTTP service when configured, controlled stub fallback."""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.core.config import get_settings
from app.services.segmentation_errors import (
    SegmentationError,
    classify_inference_http,
    classify_message,
)


def _stub_result(
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
) -> dict[str, Any]:
    return {
        "mask": {
            "format": "stub_v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "model_type": model_type,
            "voxel_count": 12480,
        },
        "overlay": {
            "type": "Segmentation",
            "schema": "medimg.annotation.v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "segments": [
                {
                    "id": 1,
                    "label": "ROI-1",
                    "color": [255, 0, 0, 128],
                    "statistics": {"volume_mm3": 842.5, "max_diameter_mm": 12.3},
                }
            ],
        },
        "metrics": {
            "volume_mm3": 842.5,
            "max_diameter_mm": 12.3,
            "mean_hu": -45.2,
            "model_type": model_type,
            "source": "stub",
            "segment_count": 1,
        },
    }


def _parse_service_response(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise SegmentationError(
            "inference response is not a JSON object",
            "invalid_response",
        )
    if "overlay" not in data or "metrics" not in data:
        raise SegmentationError(
            "inference response missing overlay or metrics",
            "invalid_response",
        )
    mask = data.get("mask") or {"format": "external", "raw": data.get("mask_uri")}
    out: dict[str, Any] = {"mask": mask, "overlay": data["overlay"], "metrics": data["metrics"]}
    if isinstance(mask, dict) and mask.get("dicom_seg"):
        out["dicom_seg"] = mask["dicom_seg"]
    if isinstance(data.get("display_hints"), dict):
        out["display_hints"] = data["display_hints"]
    return out


def run_segmentation_inference(
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    opts = options or {}

    if settings.segmentation_service_url:
        url = settings.segmentation_service_url.rstrip("/") + "/v1/segment"
        body = {
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "model_type": model_type,
            "options": opts,
        }
        try:
            with httpx.Client(timeout=settings.segmentation_service_timeout_sec) as client:
                resp = client.post(url, json=body)
                if resp.status_code >= 400:
                    kind = classify_inference_http(resp.status_code, resp.text[:800])
                    raise SegmentationError(
                        f"segmentation service HTTP {resp.status_code}: {resp.text[:800]}",
                        kind,
                    )
                result = _parse_service_response(resp.json())
                if (
                    not settings.segmentation_fallback_stub
                    and isinstance(result.get("metrics"), dict)
                    and result["metrics"].get("source") == "stub"
                ):
                    raise SegmentationError(
                        "strict mode received stub segmentation result",
                        "stub_degraded",
                    )
                return result
        except SegmentationError:
            raise
        except httpx.TimeoutException as exc:
            if not settings.segmentation_fallback_stub:
                raise SegmentationError(
                    f"segmentation service timeout after {settings.segmentation_service_timeout_sec}s: {url}",
                    "model_execution_failed",
                ) from exc
        except httpx.ConnectError as exc:
            if not settings.segmentation_fallback_stub:
                raise SegmentationError(
                    f"segmentation service connection failed ({url}): {exc}",
                    "service_unavailable",
                ) from exc
        except ValueError as exc:
            if not settings.segmentation_fallback_stub:
                raise SegmentationError(
                    f"segmentation service invalid response: {exc}",
                    "invalid_response",
                ) from exc
        except Exception as exc:
            if not settings.segmentation_fallback_stub:
                raise SegmentationError(
                    f"segmentation service failed: {exc}",
                    classify_message(str(exc)),
                ) from exc

    stub = _stub_result(study_instance_uid, series_instance_uid, model_type)
    if not settings.segmentation_fallback_stub:
        raise SegmentationError(
            "segmentation service URL not configured and fallback disabled",
            "service_unavailable",
        )
    return stub
