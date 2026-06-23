"""Extract structured annotation summaries for report structured_input (no raw masks)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.annotation_version import AnnotationVersion
from app.services import annotation_service


def _count_list(val: Any) -> int:
    return len(val) if isinstance(val, list) else 0


def _extract_labels(payload: dict[str, Any]) -> list[str]:
    labels: set[str] = set()
    if isinstance(payload.get("labels"), list):
        for x in payload["labels"]:
            if x is not None:
                labels.add(str(x))
    for key in ("regions", "segments", "results"):
        items = payload.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            for lk in ("label", "name", "type"):
                if item.get(lk):
                    labels.add(str(item[lk]))
    return sorted(labels)


def _extract_lesion_items(payload: dict[str, Any], limit: int = 20) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    regions = payload.get("regions")
    if isinstance(regions, list):
        for idx, r in enumerate(regions[:limit]):
            if not isinstance(r, dict):
                continue
            items.append(
                {
                    "kind": "region",
                    "index": idx,
                    "id": r.get("id"),
                    "label": r.get("label") or r.get("name"),
                    "geometry_type": r.get("type"),
                }
            )
    segments = payload.get("segments")
    if isinstance(segments, list):
        for idx, s in enumerate(segments[:limit]):
            if not isinstance(s, dict):
                continue
            items.append(
                {
                    "kind": "segment",
                    "index": idx,
                    "id": s.get("id"),
                    "label": s.get("label") or s.get("name"),
                }
            )
    return items


def summarize_version_payload(payload: dict[str, Any]) -> dict[str, Any]:
    regions = payload.get("regions")
    segments = payload.get("segments")
    region_n = _count_list(regions)
    segment_n = _count_list(segments)
    if segment_n == 0 and isinstance(payload.get("segment_count"), int):
        segment_n = payload["segment_count"]
    return {
        "schema": payload.get("schema"),
        "type": payload.get("type") or payload.get("kind"),
        "region_count": region_n,
        "segment_count": segment_n,
        "labels": _extract_labels(payload),
        "source_system": payload.get("source_system"),
        "import_format": payload.get("import_format"),
        "lesion_items": _extract_lesion_items(payload),
    }


def build_annotation_summary_for_report(
    db: Session,
    version_ids: list[int],
    *,
    selection_mode: str,
) -> dict[str, Any]:
    """Full annotation block for structured_input — revision-aware."""
    versions: list[dict[str, Any]] = []
    sources: set[str] = set()
    total_regions = 0
    total_segments = 0
    all_labels: set[str] = set()

    for vid in version_ids:
        v = db.get(AnnotationVersion, vid)
        if not v:
            continue
        payload = annotation_service.version_to_dict(v).get("payload") or {}
        metrics = annotation_service.version_to_dict(v).get("metrics") or {}
        summ = summarize_version_payload(payload)
        sources.add(v.source)
        total_regions += int(summ.get("region_count") or 0)
        total_segments += int(summ.get("segment_count") or 0)
        for lb in summ.get("labels") or []:
            all_labels.add(str(lb))
        versions.append(
            {
                "annotation_version_id": v.id,
                "annotation_set_id": v.annotation_set_id,
                "version_number": v.version_number,
                "source": v.source,
                "status": v.status,
                "change_note": v.change_note,
                "created_at": v.created_at.isoformat() if v.created_at else None,
                "summary": summ,
                "metrics": metrics if isinstance(metrics, dict) else None,
            }
        )

    SOURCE_PRIORITY = {"imported": 0, "ai_corrected": 0, "manual": 1, "ai": 2}

    def pri(s: str) -> int:
        return SOURCE_PRIORITY.get(s, 9)

    primary_source = None
    if versions:
        primary_source = min(versions, key=lambda x: pri(x["source"]))["source"]

    annotation_summary = {
        "version_count": len(versions),
        "total_region_count": total_regions,
        "total_segment_count": total_segments,
        "distinct_labels": sorted(all_labels),
        "by_source": {s: sum(1 for v in versions if v["source"] == s) for s in sources},
    }

    return {
        "selection_mode": selection_mode,
        "selected_annotation_version_ids": version_ids,
        "annotation_sources": sorted(sources),
        "has_imported_annotation": "imported" in sources,
        "has_ai_corrected_annotation": "ai_corrected" in sources,
        "has_manual_annotation": "manual" in sources,
        "has_ai_annotation": "ai" in sources,
        "is_revision_based": bool(sources & {"imported", "ai_corrected", "manual"}),
        "primary_annotation_source": primary_source,
        "annotation_summary": annotation_summary,
        "annotation_versions": versions,
    }