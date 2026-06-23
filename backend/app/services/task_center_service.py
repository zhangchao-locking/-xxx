"""Unified read model for async jobs across portals."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.patient_sync_log import PatientSyncLog
from app.models.research_experiment import ResearchExperiment
from app.models.task import Task


def list_tasks(db: Session, task_type: str | None = None, limit: int = 50) -> list[dict]:
    out: list[dict] = []
    q = select(Task).order_by(Task.id.desc()).limit(limit)
    if task_type:
        q = q.where(Task.task_type == task_type)
    for t in db.scalars(q).all():
        out.append(
            {
                "kind": "clinical_task",
                "id": t.id,
                "task_type": t.task_type,
                "status": t.status,
                "progress": t.progress,
                "study_instance_uid": t.study_instance_uid,
                "error_message": t.error_message,
                "created_at": t.created_at,
                "completed_at": t.completed_at,
            }
        )
    for log in db.scalars(
        select(PatientSyncLog).order_by(PatientSyncLog.id.desc()).limit(limit)
    ).all():
        out.append(
            {
                "kind": "patient_sync",
                "id": log.id,
                "report_id": log.report_id,
                "status": log.status,
                "action": log.action,
                "created_at": log.created_at,
            }
        )
    for exp in db.scalars(
        select(ResearchExperiment).order_by(ResearchExperiment.id.desc()).limit(limit)
    ).all():
        out.append(
            {
                "kind": "research_experiment",
                "id": exp.id,
                "experiment_type": exp.experiment_type,
                "status": exp.status,
                "progress": exp.progress,
                "dataset_id": exp.dataset_id,
                "error_message": exp.error_message,
                "completed_at": exp.completed_at,
            }
        )
    out.sort(key=lambda x: str(x.get("created_at") or x.get("completed_at") or ""), reverse=True)
    return out[:limit]