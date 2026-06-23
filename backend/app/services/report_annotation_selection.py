"""Pick annotation versions for report generation (source priority rules)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.annotation_version import AnnotationVersion
from app.services import annotation_service

# Lower number = higher priority for report input
SOURCE_PRIORITY: dict[str, int] = {
    "imported": 0,
    "ai_corrected": 0,
    "manual": 1,
    "ai": 2,
}

DEFAULT_PRIORITY = 9


def _priority(source: str | None) -> int:
    return SOURCE_PRIORITY.get(source or "", DEFAULT_PRIORITY)


def list_study_annotation_versions(
    db: Session,
    study_instance_uid: str,
    *,
    series_instance_uid: str | None = None,
) -> list[AnnotationVersion]:
    sets = annotation_service.list_sets(db, study_instance_uid, series_instance_uid)
    out: list[AnnotationVersion] = []
    for s in sets:
        out.extend(annotation_service.list_versions(db, s.id))
    return out


def pick_best_version_per_set(versions: list[AnnotationVersion]) -> list[AnnotationVersion]:
    by_set: dict[int, AnnotationVersion] = {}
    for v in versions:
        cur = by_set.get(v.annotation_set_id)
        if cur is None:
            by_set[v.annotation_set_id] = v
            continue
        if _priority(v.source) < _priority(cur.source):
            by_set[v.annotation_set_id] = v
        elif _priority(v.source) == _priority(cur.source) and v.version_number > cur.version_number:
            by_set[v.annotation_set_id] = v
    return sorted(by_set.values(), key=lambda x: (x.annotation_set_id, -x.version_number))


def resolve_annotation_version_ids_for_report(
    db: Session,
    study_instance_uid: str,
    explicit_ids: list[int] | None,
    *,
    series_instance_uid: str | None = None,
) -> tuple[list[int], str]:
    """
    Returns (version_ids, selection_mode).
    explicit_ids: use as-is when non-empty (validated to belong to study).
  auto: best version per annotation set by source priority.
    """
    if explicit_ids:
        valid: list[int] = []
        study_versions = list_study_annotation_versions(
            db, study_instance_uid, series_instance_uid=series_instance_uid
        )
        allowed = {v.id for v in study_versions}
        for vid in explicit_ids:
            if vid in allowed:
                valid.append(vid)
        if not valid:
            raise ValueError("annotation_version_ids not found for this study")
        return valid, "explicit"

    picked = pick_best_version_per_set(
        list_study_annotation_versions(db, study_instance_uid, series_instance_uid=series_instance_uid)
    )
    return [v.id for v in picked], "auto"


def build_annotation_report_context(
    db: Session,
    version_ids: list[int],
    *,
    selection_mode: str,
) -> dict:
    from app.services.report_annotation_summary import build_annotation_summary_for_report

    return build_annotation_summary_for_report(db, version_ids, selection_mode=selection_mode)


def recommend_annotation_version_ids(
    db: Session,
    study_instance_uid: str,
    *,
    series_instance_uid: str | None = None,
) -> dict:
    ids, mode = resolve_annotation_version_ids_for_report(
        db, study_instance_uid, None, series_instance_uid=series_instance_uid
    )
    ctx = build_annotation_report_context(db, ids, selection_mode=mode)
    return {
        "recommended_annotation_version_ids": ids,
        "selection_mode": mode,
        "priority_rule": "imported/ai_corrected > manual > ai (per set, latest version within tier)",
        **ctx,
    }