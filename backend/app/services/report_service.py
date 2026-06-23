import json
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai_segmentation_result import AiSegmentationResult
from app.models.annotation_version import AnnotationVersion
from app.models.patient import Patient
from app.models.report_document import ReportDocument
from app.models.report_template import ReportTemplate
from app.models.study import Study
from app.schemas.clinical import ReportGenerateRequest, ReportReviewRequest, ReportUpdateRequest
from app.services import artifact_storage
from app.services.report_annotation_selection import (
    build_annotation_report_context,
    resolve_annotation_version_ids_for_report,
)
from app.services.report_findings_builder import annotation_basis_note
from app.services.report_generator_adapter import generate_report_body


def _loads_list(s: str | None) -> list[int]:
    if not s:
        return []
    return json.loads(s)


def _loads_obj(s: str | None) -> dict | None:
    if not s:
        return None
    return json.loads(s)


def ensure_us_thyroid_template(db: Session) -> ReportTemplate:
    tpl = db.scalars(select(ReportTemplate).where(ReportTemplate.code == "us_thyroid_v1")).first()
    if tpl:
        return tpl
    tpl = ReportTemplate(
        code="us_thyroid_v1",
        name="甲状腺超声报告（样板）",
        modality="US",
        body_schema_json=json.dumps(
            {"sections": ["clinical_info", "exam_info", "findings", "impression", "recommendation"]},
            ensure_ascii=False,
        ),
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return tpl


def ensure_default_template(db: Session) -> ReportTemplate:
    tpl = db.scalars(select(ReportTemplate).where(ReportTemplate.code == "generic_imaging")).first()
    if tpl:
        return tpl
    tpl = ReportTemplate(
        code="generic_imaging",
        name="通用影像报告",
        modality="CT",
        body_schema_json=json.dumps(
            {
                "sections": ["clinical_info", "exam_info", "findings", "impression", "recommendation"],
            },
            ensure_ascii=False,
        ),
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return tpl


def aggregate_structured_input(
    db: Session,
    study_instance_uid: str,
    annotation_version_ids: list[int] | None,
    ai_result_ids: list[int] | None,
    extra: dict | None,
    *,
    annotation_context: dict | None = None,
) -> dict:
    study = db.scalars(select(Study).where(Study.study_instance_uid == study_instance_uid)).first()
    patient_row = db.get(Patient, study.patient_id) if study else None
    patient = {
        "id": patient_row.patient_id if patient_row else None,
        "name": patient_row.patient_name if patient_row else None,
    }
    study_info = {
        "study_instance_uid": study_instance_uid,
        "study_date": study.study_date if study else None,
        "study_description": study.study_description if study else None,
        "modalities": study.modalities if study else None,
        "accession_number": study.accession_number if study else None,
    }

    lesion_metrics = []
    ann_ids = annotation_version_ids or []
    for vid in ann_ids:
        v = db.get(AnnotationVersion, vid)
        if v and v.metrics_json:
            m = json.loads(v.metrics_json)
            m["annotation_version_id"] = v.id
            lesion_metrics.append(m)

    ai_ids = ai_result_ids or []
    for rid in ai_ids:
        r = db.get(AiSegmentationResult, rid)
        if r and r.metrics_json:
            m = json.loads(r.metrics_json)
            m["ai_result_id"] = r.id
            lesion_metrics.append(m)

    if not ai_ids and not ann_ids:
        results = db.scalars(
            select(AiSegmentationResult).where(AiSegmentationResult.study_instance_uid == study_instance_uid)
        ).all()
        for r in results:
            if r.metrics_json:
                m = json.loads(r.metrics_json)
                m["ai_result_id"] = r.id
                lesion_metrics.append(m)

    out = {
        "study_instance_uid": study_instance_uid,
        "patient": patient,
        "study": study_info,
        "selected_annotation_version_ids": ann_ids,
        "lesion_metrics": lesion_metrics,
        "ai_result_ids": ai_result_ids or [],
    }
    if annotation_context:
        out["annotation_context"] = annotation_context
        out["annotation_sources"] = annotation_context.get("annotation_sources", [])
        out["annotation_summary"] = annotation_context.get("annotation_summary", {})
        out["annotation_versions"] = annotation_context.get("annotation_versions", [])
        out["has_imported_annotation"] = annotation_context.get("has_imported_annotation", False)
        out["has_ai_corrected_annotation"] = annotation_context.get("has_ai_corrected_annotation", False)
        out["has_manual_annotation"] = annotation_context.get("has_manual_annotation", False)
        out["has_ai_annotation"] = annotation_context.get("has_ai_annotation", False)
        out["is_revision_based"] = annotation_context.get("is_revision_based", False)
        out["primary_annotation_source"] = annotation_context.get("primary_annotation_source")
    out["annotation_basis_note"] = annotation_basis_note(out)
    # US TN3K: lift report_summary / detector from latest AI metrics
    for m in reversed(out.get("lesion_metrics") or []):
        if not isinstance(m, dict):
            continue
        if m.get("report_summary") and not out.get("report_summary"):
            out["report_summary"] = m["report_summary"]
        if m.get("detector_summary") and not out.get("detector_summary"):
            out["detector_summary"] = m["detector_summary"]
        if out.get("report_summary"):
            break
    if not out.get("modality") and out.get("report_summary", {}).get("modality"):
        out["modality"] = out["report_summary"]["modality"]
    if not out.get("body_part") and out.get("report_summary", {}).get("body_part"):
        out["body_part"] = out["report_summary"]["body_part"]
    if extra:
        out.update(extra)
    return out


def _next_report_version_number(db: Session, study_instance_uid: str) -> int:
    n = db.scalar(
        select(func.max(ReportDocument.version_number)).where(
            ReportDocument.study_instance_uid == study_instance_uid
        )
    )
    return int(n or 0) + 1


def generate_report(db: Session, body: ReportGenerateRequest) -> ReportDocument:
    tpl = ensure_default_template(db)
    if body.template_code:
        alt = db.scalars(select(ReportTemplate).where(ReportTemplate.code == body.template_code)).first()
        if alt:
            tpl = alt
    study_row = db.scalars(select(Study).where(Study.study_instance_uid == body.study_instance_uid)).first()
    if study_row and study_row.modalities and "US" in str(study_row.modalities).upper():
        if not body.template_code or body.template_code in ("generic_imaging", "us_thyroid_v1"):
            tpl = ensure_us_thyroid_template(db)

    series_uid = None
    if body.extra_context and isinstance(body.extra_context.get("series_instance_uid"), str):
        series_uid = body.extra_context["series_instance_uid"]

    ann_ids, selection_mode = resolve_annotation_version_ids_for_report(
        db,
        body.study_instance_uid,
        body.annotation_version_ids,
        series_instance_uid=series_uid,
    )
    ann_ctx = build_annotation_report_context(db, ann_ids, selection_mode=selection_mode)

    structured = aggregate_structured_input(
        db,
        body.study_instance_uid,
        ann_ids,
        body.ai_result_ids,
        body.extra_context,
        annotation_context=ann_ctx,
    )
    generated = generate_report_body(structured, tpl.code)

    rev_tag = ""
    if ann_ctx.get("is_revision_based"):
        rev_tag = " · 修订标注"
    elif ann_ctx.get("primary_annotation_source") == "ai":
        rev_tag = " · AI标注"

    doc = ReportDocument(
        study_instance_uid=body.study_instance_uid,
        template_id=tpl.id,
        status="draft",
        version_number=_next_report_version_number(db, body.study_instance_uid),
        title=f"报告 · {body.study_instance_uid[:32]}…{rev_tag}",
        structured_input_json=json.dumps(structured, ensure_ascii=False),
        content_json=json.dumps(generated["sections"], ensure_ascii=False),
        content_html=generated["html"],
        annotation_version_ids_json=json.dumps(ann_ids, ensure_ascii=False),
        ai_result_ids_json=json.dumps(body.ai_result_ids or [], ensure_ascii=False),
        created_by_user_id=body.created_by_user_id,
        patient_sync_status="not_synced",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def list_reports(db: Session, study_instance_uid: str) -> list[ReportDocument]:
    q = select(ReportDocument).where(ReportDocument.study_instance_uid == study_instance_uid)
    return list(db.scalars(q.order_by(ReportDocument.id.desc())).all())


def get_report(db: Session, report_id: int) -> ReportDocument | None:
    return db.get(ReportDocument, report_id)


def update_report(db: Session, report_id: int, body: ReportUpdateRequest) -> ReportDocument:
    doc = get_report(db, report_id)
    if not doc:
        raise ValueError("report not found")
    if doc.status == "archived":
        raise ValueError("archived report is read-only")
    if body.title is not None:
        doc.title = body.title
    if body.content_html is not None:
        doc.content_html = body.content_html
    if body.content is not None:
        doc.content_json = json.dumps(body.content, ensure_ascii=False)
    if body.status is not None:
        doc.status = body.status
    db.commit()
    db.refresh(doc)
    return doc


def review_report(db: Session, report_id: int, body: ReportReviewRequest) -> ReportDocument:
    doc = get_report(db, report_id)
    if not doc:
        raise ValueError("report not found")
    action = body.action
    if action == "submit":
        doc.status = "pending_review"
    elif action == "approve":
        doc.status = "approved"
        doc.reviewed_by_user_id = body.reviewer_user_id
    elif action == "reject":
        doc.status = "rejected"
        doc.reviewed_by_user_id = body.reviewer_user_id
    elif action == "archive":
        doc.status = "archived"
        doc.archived_at = datetime.now(timezone.utc)
        doc.reviewed_by_user_id = body.reviewer_user_id
    db.commit()
    db.refresh(doc)
    return doc


def export_pdf(db: Session, report_id: int) -> tuple[str, bytes]:
    from app.services.pdf_service import build_report_pdf

    doc = get_report(db, report_id)
    if not doc:
        raise ValueError("report not found")
    sections = _loads_obj(doc.content_json) or {}
    pdf_bytes = build_report_pdf(doc.title or "影像诊断报告", sections, doc.content_html)

    rel = f"reports/{report_id}.pdf"
    path = artifact_storage.save_bytes(rel, pdf_bytes)
    doc.pdf_storage_uri = artifact_storage.public_uri(rel)
    db.commit()
    return doc.pdf_storage_uri, pdf_bytes


def document_to_out(doc: ReportDocument) -> dict:
    structured = _loads_obj(doc.structured_input_json) or {}
    ann_ctx = structured.get("annotation_context") or {}
    return {
        "id": doc.id,
        "study_instance_uid": doc.study_instance_uid,
        "template_id": doc.template_id,
        "status": doc.status,
        "version_number": doc.version_number,
        "title": doc.title,
        "structured_input": structured,
        "content": _loads_obj(doc.content_json),
        "content_html": doc.content_html,
        "annotation_version_ids": _loads_list(doc.annotation_version_ids_json),
        "ai_result_ids": _loads_list(doc.ai_result_ids_json),
        "annotation_sources": structured.get("annotation_sources")
        or ann_ctx.get("annotation_sources")
        or [],
        "primary_annotation_source": structured.get("primary_annotation_source")
        or ann_ctx.get("primary_annotation_source"),
        "is_revision_based": structured.get("is_revision_based")
        if "is_revision_based" in structured
        else ann_ctx.get("is_revision_based", False),
        "annotation_selection_mode": ann_ctx.get("selection_mode"),
        "report_generation_mode": (content := _loads_obj(doc.content_json) or {}).get(
            "report_generation_mode"
        ),
        "llm_provider": content.get("llm_provider"),
        "llm_model": content.get("llm_model"),
        "patient_sync_status": doc.patient_sync_status,
        "pdf_storage_uri": doc.pdf_storage_uri,
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
        "archived_at": doc.archived_at,
    }