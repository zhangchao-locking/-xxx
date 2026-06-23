"""Patient portal sync: queue + read API for archived reports."""

import json
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.patient_sync_log import PatientSyncLog
from app.models.report_document import ReportDocument
from app.services import report_service


def build_patient_payload(doc: ReportDocument) -> dict:
    structured = json.loads(doc.structured_input_json) if doc.structured_input_json else {}
    patient = (structured.get("patient") or {}) if isinstance(structured, dict) else {}
    return {
        "report_id": doc.id,
        "study_instance_uid": doc.study_instance_uid,
        "title": doc.title,
        "status": doc.status,
        "content_html": doc.content_html,
        "pdf_uri": doc.pdf_storage_uri,
        "patient_id": patient.get("id"),
        "archived_at": doc.archived_at.isoformat() if doc.archived_at else None,
        "version": doc.version_number,
    }


def queue_sync(db: Session, report_id: int) -> PatientSyncLog:
    doc = report_service.get_report(db, report_id)
    if not doc:
        raise ValueError("report not found")
    if doc.status not in ("approved", "archived"):
        raise ValueError("only approved or archived reports can sync to patient")
    payload = build_patient_payload(doc)
    log = PatientSyncLog(
        report_id=report_id,
        action="push_patient_portal",
        status="queued",
        payload_json=json.dumps(payload, ensure_ascii=False),
    )
    doc.patient_sync_status = "queued"
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def mark_synced(db: Session, report_id: int) -> ReportDocument:
    doc = report_service.get_report(db, report_id)
    if not doc:
        raise ValueError("report not found")
    doc.patient_sync_status = "synced"
    log = PatientSyncLog(
        report_id=report_id,
        action="push_patient_portal",
        status="synced",
        payload_json=doc.structured_input_json,
    )
    db.add(log)
    db.commit()
    db.refresh(doc)
    return doc


def list_patient_visible_reports(db: Session, patient_id: str) -> list[dict]:
    """Patient portal read: archived + synced reports for this patient_id (DICOM PID)."""
    q = select(ReportDocument).where(
        ReportDocument.patient_sync_status == "synced",
        ReportDocument.status == "archived",
    )
    docs = list(db.scalars(q).all())
    out = []
    for doc in docs:
        structured = json.loads(doc.structured_input_json) if doc.structured_input_json else {}
        pid = (structured.get("patient") or {}).get("id")
        if str(pid) != str(patient_id):
            continue
        out.append(build_patient_payload(doc))
    return out