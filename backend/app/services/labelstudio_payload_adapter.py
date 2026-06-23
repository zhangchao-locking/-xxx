"""
Convert LabelStudio export shapes into platform annotation payload.

Convention (until real LS samples are wired):
  {
    "format": "medimg.labelstudio.v1" | omitted,
    "results": [ { "label": str, "type": "rectangle"|..., "value": {...} } ],
    "annotations": alias of results
  }

Platform payloads already using schema medimg.annotation.* pass through unchanged.
"""

from __future__ import annotations

from typing import Any


def _region_count(payload: dict[str, Any]) -> int:
    for key in ("regions", "segments", "results", "annotations"):
        val = payload.get(key)
        if isinstance(val, list):
            return len(val)
    if isinstance(payload.get("segment_count"), int):
        return payload["segment_count"]
    return 0


def summarize_platform_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": payload.get("schema") or "—",
        "type": payload.get("type") or payload.get("kind") or "—",
        "regions": _region_count(payload),
        "segments": len(payload["segments"]) if isinstance(payload.get("segments"), list) else "—",
        "source": payload.get("source") or payload.get("source_system") or "—",
    }


def labelstudio_to_platform_annotation_payload(
    raw: dict[str, Any],
    *,
    study_instance_uid: str,
    series_instance_uid: str | None,
    session_id: int,
    external_task_id: str | None = None,
    external_project_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """
    Map external JSON -> platform annotation version payload (+ optional metrics).
    """
    if not raw:
        raise ValueError("import payload is empty")

    schema = str(raw.get("schema") or "")
    if schema.startswith("medimg.annotation"):
        metrics = raw.get("metrics") if isinstance(raw.get("metrics"), dict) else None
        return raw, metrics

    fmt = str(raw.get("format") or "")
    items = raw.get("results")
    if items is None:
        items = raw.get("annotations")
    if items is None and isinstance(raw.get("task"), dict):
        items = raw["task"].get("annotations")
    if not isinstance(items, list):
        items = []

    regions: list[dict[str, Any]] = []
    labels: set[str] = set()
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        label = item.get("label") or item.get("type") or f"region_{idx}"
        labels.add(str(label))
        regions.append(
            {
                "id": item.get("id") or f"ls_{idx}",
                "label": str(label),
                "geometry": item.get("value") or item.get("geometry") or item,
                "meta": {k: v for k, v in item.items() if k not in ("value", "geometry")},
            }
        )

    platform: dict[str, Any] = {
        "schema": "medimg.annotation.payload.v1",
        "type": "labelstudio_import",
        "source_system": "labelstudio",
        "study_instance_uid": study_instance_uid,
        "series_instance_uid": series_instance_uid,
        "regions": regions,
        "labels": sorted(labels),
        "import_format": fmt or "medimg.labelstudio.v1",
        "external": {
            "session_id": session_id,
            "task_id": external_task_id,
            "project_id": external_project_id,
        },
    }
    if raw.get("raw_labelstudio"):
        platform["raw_labelstudio"] = raw["raw_labelstudio"]

    metrics: dict[str, Any] | None = None
    if isinstance(raw.get("metrics"), dict):
        metrics = raw["metrics"]
    elif regions:
        metrics = {"region_count": len(regions)}

    return platform, metrics


def platform_annotation_to_labelstudio_prelabel(
    platform_payload: dict[str, Any],
    *,
    study_instance_uid: str,
    series_instance_uid: str | None,
    platform_version_id: int,
    platform_version_number: int | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """
    Platform annotation version -> LabelStudio-oriented prelabel document.

    Output schema: medimg.labelstudio.prelabel.v1
    Suitable for LS task.data / predictions / import API (adapt when real LS samples arrive).
    """
    results: list[dict[str, Any]] = []
    regions = platform_payload.get("regions")
    if isinstance(regions, list):
        for idx, r in enumerate(regions):
            if not isinstance(r, dict):
                continue
            label = r.get("label") or r.get("name") or f"region_{idx}"
            geom = r.get("geometry") or r.get("contour") or r.get("mask_ref") or r
            results.append(
                {
                    "id": r.get("id") or f"pre_{idx}",
                    "type": r.get("type") or "region",
                    "label": str(label),
                    "value": geom if isinstance(geom, dict) else {"raw": geom},
                    "origin": "platform_prelabel",
                }
            )
    segments = platform_payload.get("segments")
    if isinstance(segments, list):
        for idx, s in enumerate(segments):
            if not isinstance(s, dict):
                continue
            label = s.get("label") or s.get("name") or f"segment_{idx}"
            results.append(
                {
                    "id": s.get("id") or f"seg_{idx}",
                    "type": "segmentation",
                    "label": str(label),
                    "value": s.get("geometry") or s.get("mask") or s,
                    "origin": "platform_prelabel",
                }
            )
    if not results and platform_payload.get("overlay"):
        results.append(
            {
                "id": "overlay_ref",
                "type": "reference",
                "label": "ai_overlay",
                "value": platform_payload.get("overlay"),
                "origin": "platform_prelabel",
            }
        )

    return {
        "format": "medimg.labelstudio.prelabel.v1",
        "study_instance_uid": study_instance_uid,
        "series_instance_uid": series_instance_uid,
        "platform_version_id": platform_version_id,
        "platform_version_number": platform_version_number,
        "platform_source": source,
        "platform_schema": platform_payload.get("schema"),
        "results": results,
        "meta": {
            "region_count": len(results),
            "platform_type": platform_payload.get("type"),
        },
    }


def prelabel_to_labelstudio_predictions(prelabel_payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Map medimg.labelstudio.prelabel.v1 -> LS task predictions[] (convention)."""
    if not prelabel_payload:
        return []
    results = prelabel_payload.get("results")
    if not isinstance(results, list) or not results:
        return []
    return [
        {
            "model_version": "medimg-platform-prelabel",
            "score": 1.0,
            "result": results,
        }
    ]


def platform_context_to_labelstudio_task_payload(
    *,
    study_instance_uid: str,
    series_instance_uid: str | None,
    medimg_session: int,
    annotation_set_id: int | None,
    annotation_version_id: int | None,
    prelabel_payload: dict[str, Any] | None,
    source_page: str = "clinical_workbench",
    external_project_id: str | None = None,
) -> dict[str, Any]:
    """
    Platform launch context -> Label Studio task creation document.

    Schema: medimg.labelstudio.task.v1
    - data: task fields for LS labeling UI
    - predictions: optional pre-annotations (from prelabel_payload)
    - meta: platform traceability
    """
    data: dict[str, Any] = {
        "study_instance_uid": study_instance_uid,
        "series_instance_uid": series_instance_uid,
        "medimg_session": medimg_session,
        "annotation_set_id": annotation_set_id,
        "annotation_version_id": annotation_version_id,
        "source_page": source_page,
    }
    if prelabel_payload:
        data["prelabel_format"] = prelabel_payload.get("format")
        data["platform_version_id"] = prelabel_payload.get("platform_version_id")

    predictions = prelabel_to_labelstudio_predictions(prelabel_payload)

    return {
        "format": "medimg.labelstudio.task.v1",
        "project_id": external_project_id,
        "data": data,
        "predictions": predictions if predictions else None,
        "meta": {
            "medimg_session": medimg_session,
            "study_instance_uid": study_instance_uid,
            "has_prelabel": bool(predictions),
            "prelabel_region_count": (
                len(prelabel_payload.get("results") or [])
                if isinstance(prelabel_payload, dict)
                else 0
            ),
        },
    }


def extract_labelstudio_import_payload(webhook_body: dict[str, Any]) -> dict[str, Any]:
    """Normalize webhook / callback body to import payload for labelstudio_to_platform."""
    if webhook_body.get("payload") and isinstance(webhook_body["payload"], dict):
        return webhook_body["payload"]
    if webhook_body.get("annotation") and isinstance(webhook_body["annotation"], dict):
        return webhook_body["annotation"]
    if webhook_body.get("result") and isinstance(webhook_body["result"], dict):
        return webhook_body["result"]
    if webhook_body.get("results") or webhook_body.get("annotations"):
        return webhook_body
    task = webhook_body.get("task")
    if isinstance(task, dict):
        if isinstance(task.get("annotations"), list):
            return {"results": task["annotations"], "task": task}
        if isinstance(task.get("data"), dict):
            return task["data"]
    return webhook_body