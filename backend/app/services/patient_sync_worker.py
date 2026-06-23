"""Background worker: process queued patient_sync_log entries."""

import json
import logging
import threading
import time

import httpx
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.patient_sync_log import PatientSyncLog
from app.models.report_document import ReportDocument
from app.services import patient_sync_service

logger = logging.getLogger(__name__)
_stop = threading.Event()
_thread: threading.Thread | None = None


def _process_one(db, log: PatientSyncLog) -> None:
    doc = db.get(ReportDocument, log.report_id)
    if not doc:
        log.status = "failed"
        db.commit()
        return
    payload = json.loads(log.payload_json or "{}")
    settings = get_settings()
    if settings.patient_portal_webhook_url:
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(settings.patient_portal_webhook_url, json=payload)
                resp.raise_for_status()
        except Exception as exc:
            log.status = "failed"
            log.payload_json = json.dumps(
                {"error": str(exc)[:500], "original": payload}, ensure_ascii=False
            )
            db.commit()
            return
    doc.patient_sync_status = "synced"
    log.status = "synced"
    db.commit()
    logger.info("patient sync report_id=%s log_id=%s synced", doc.id, log.id)


def run_once() -> int:
    db = SessionLocal()
    n = 0
    try:
        logs = list(
            db.scalars(
                select(PatientSyncLog)
                .where(PatientSyncLog.status == "queued")
                .order_by(PatientSyncLog.id)
                .limit(20)
            ).all()
        )
        for log in logs:
            log.status = "processing"
            db.commit()
            _process_one(db, log)
            n += 1
    finally:
        db.close()
    return n


def _loop() -> None:
    settings = get_settings()
    while not _stop.is_set():
        try:
            run_once()
        except Exception:
            logger.exception("patient sync worker tick failed")
        _stop.wait(settings.patient_sync_worker_interval_sec)


def start_worker() -> None:
    global _thread
    settings = get_settings()
    if not settings.patient_sync_worker_enabled:
        return
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, daemon=True, name="patient-sync-worker")
    _thread.start()
    logger.info("patient sync worker started")


def stop_worker() -> None:
    _stop.set()