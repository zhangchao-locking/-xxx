"""Suggest regenerating report when newer revision annotations exist."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.report_document import ReportDocument
from app.services.report_annotation_selection import recommend_annotation_version_ids


def report_regeneration_hint(
    db: Session,
    report: ReportDocument,
    *,
    series_instance_uid: str | None = None,
) -> dict:
    used_ids = set()
    if report.annotation_version_ids_json:
        import json

        used_ids = set(json.loads(report.annotation_version_ids_json))

    rec = recommend_annotation_version_ids(
        db,
        report.study_instance_uid,
        series_instance_uid=series_instance_uid,
    )
    recommended = set(rec.get("recommended_annotation_version_ids") or [])

    if not recommended:
        return {"should_regenerate": False, "reason": "no_annotations"}

    if recommended == used_ids:
        return {"should_regenerate": False, "reason": "up_to_date"}

    if not used_ids:
        return {
            "should_regenerate": True,
            "reason": "report_has_no_annotation_ids",
            "recommended_annotation_version_ids": list(recommended),
            "message": "当前报告未绑定标注版本，建议使用自动优选标注重新生成草稿。",
        }

    # Higher-priority source in recommendation vs what report used
    used_sources = set()
    for vid in used_ids:
        from app.models.annotation_version import AnnotationVersion

        v = db.get(AnnotationVersion, vid)
        if v:
            used_sources.add(v.source)

    rec_has_revision = rec.get("has_imported_annotation") or rec.get("has_ai_corrected_annotation")
    used_only_ai = used_sources <= {"ai"} and rec_has_revision

    newer_ids = recommended - used_ids
    if used_only_ai or newer_ids:
        return {
            "should_regenerate": True,
            "reason": "newer_revision_available" if used_only_ai else "different_recommendation",
            "recommended_annotation_version_ids": list(recommended),
            "used_annotation_version_ids": list(used_ids),
            "message": "发现更高优先级的修订标注版本，建议基于修订版重新生成报告草稿（不会自动覆盖现有报告）。",
        }

    return {"should_regenerate": False, "reason": "no_upgrade_needed"}