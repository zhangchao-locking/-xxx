"""Patient portal: studies and reports visible to authenticated patient."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.patient_auth import PatientPrincipal
from app.models.report_document import ReportDocument
from app.models.study import Study
from app.services import patient_sync_service
from app.services.viewer_urls import build_viewer_launch_url


def _report_for_study(db: Session, study_uid: str, patient_id: str) -> ReportDocument | None:
    q = select(ReportDocument).where(
        ReportDocument.study_instance_uid == study_uid,
        ReportDocument.status == "archived",
        ReportDocument.patient_sync_status == "synced",
    )
    for doc in db.scalars(q).all():
        structured = json.loads(doc.structured_input_json) if doc.structured_input_json else {}
        pid = (structured.get("patient") or {}).get("id")
        if str(pid) == str(patient_id):
            return doc
    return None


def list_my_exams(db: Session, principal: PatientPrincipal) -> list[dict]:
    studies = db.scalars(select(Study).where(Study.patient_id == principal.internal_id)).all()
    out = []
    for s in studies:
        doc = _report_for_study(db, s.study_instance_uid, principal.patient_id)
        out.append(
            {
                "study_instance_uid": s.study_instance_uid,
                "study_date": s.study_date,
                "study_description": s.study_description,
                "modalities": s.modalities,
                "accession_number": s.accession_number,
                "report_status": doc.status if doc else None,
                "report_id": doc.id if doc else None,
                "has_synced_report": doc is not None,
                "patient_sync_status": doc.patient_sync_status if doc else None,
            }
        )
    out.sort(key=lambda x: x.get("study_date") or "", reverse=True)
    return out


def get_exam_detail(db: Session, principal: PatientPrincipal, study_uid: str) -> dict:
    study = db.scalars(
        select(Study).where(
            Study.study_instance_uid == study_uid,
            Study.patient_id == principal.internal_id,
        )
    ).first()
    if not study:
        raise ValueError("exam not found or access denied")
    doc = _report_for_study(db, study_uid, principal.patient_id)
    return {
        "study_instance_uid": study.study_instance_uid,
        "study_date": study.study_date,
        "study_description": study.study_description,
        "modalities": study.modalities,
        "accession_number": study.accession_number,
        "patient_id": principal.patient_id,
        "patient_name": principal.patient_name,
        "report_id": doc.id if doc else None,
        "has_synced_report": doc is not None,
        "viewer_url": build_viewer_launch_url(study_uid),
    }


def get_report_for_patient(db: Session, principal: PatientPrincipal, report_id: int) -> dict:
    doc = db.get(ReportDocument, report_id)
    if not doc:
        raise ValueError("report not found")
    if doc.status != "archived" or doc.patient_sync_status != "synced":
        raise ValueError("report not available to patient")
    structured = json.loads(doc.structured_input_json) if doc.structured_input_json else {}
    pid = (structured.get("patient") or {}).get("id")
    if str(pid) != str(principal.patient_id):
        raise ValueError("access denied")
    payload = patient_sync_service.build_patient_payload(doc)
    payload["structured_input"] = structured
    payload["content"] = json.loads(doc.content_json) if doc.content_json else None
    return payload


def assert_report_pdf_access(db: Session, principal: PatientPrincipal, report_id: int) -> None:
    get_report_for_patient(db, principal, report_id)