"""Seed / refresh benchmark research dataset (default id=4) with all platform studies."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models.ai_segmentation_result import AiSegmentationResult
from app.models.annotation_set import AnnotationSet
from app.models.annotation_version import AnnotationVersion
from app.models.patient import Patient
from app.models.report_document import ReportDocument
from app.models.research_dataset import ResearchDataset
from app.models.research_dataset_member import ResearchDatasetMember
from app.models.study import Study
from app.services import research_anonymization, research_service


def _infer_modality(study: Study) -> str:
    if study.modalities:
        return study.modalities.split(",")[0].strip().upper()
    uid = (study.study_instance_uid or "").upper()
    if ".US.NATIVE." in uid:
        return "US"
    if "BRATS" in uid:
        return "MR"
    return "CT"


def _build_payload(db, study: Study) -> dict:
    uid = study.study_instance_uid
    patient = db.get(Patient, study.patient_id)
    ann_metrics: list[dict] = []
    ai_metrics: list[dict] = []
    for v in db.scalars(
        select(AnnotationVersion)
        .join(AnnotationSet, AnnotationVersion.annotation_set_id == AnnotationSet.id)
        .where(AnnotationSet.study_instance_uid == uid)
    ).all():
        if v.metrics_json:
            ann_metrics.append(json.loads(v.metrics_json))
    for r in db.scalars(
        select(AiSegmentationResult).where(AiSegmentationResult.study_instance_uid == uid)
    ).all():
        if r.metrics_json:
            ai_metrics.append(json.loads(r.metrics_json))
    modality = _infer_modality(study)
    has_ai = 1 if ai_metrics else 0
    payload = research_anonymization.build_member_anonymized_payload(
        uid,
        patient.patient_id if patient else None,
        ann_metrics,
        ai_metrics,
        modality=modality,
        platform_proxies={
            "has_ai_segmentation": has_ai,
            "modality_group": modality,
        },
        label_status="unavailable",
        outcome_label=None,
    )
    return payload


def main(dataset_id: int = 4) -> int:
    db = SessionLocal()
    try:
        ds = db.get(ResearchDataset, dataset_id)
        if not ds:
            print(f"dataset {dataset_id} not found")
            return 1
        studies = db.scalars(select(Study).order_by(Study.id)).all()
        uids = [s.study_instance_uid for s in studies]
        added = research_service.add_members(db, dataset_id, uids, apply_anonymization=True)
        print(f"added {added} new members to dataset #{dataset_id}")

        refreshed = 0
        for study in studies:
            member = db.scalars(
                select(ResearchDatasetMember).where(
                    ResearchDatasetMember.dataset_id == dataset_id,
                    ResearchDatasetMember.study_instance_uid == study.study_instance_uid,
                )
            ).first()
            if not member:
                continue
            payload = _build_payload(db, study)
            member.anonymized_payload_json = research_anonymization.dumps_payload(payload)
            refreshed += 1
        if refreshed:
            ds.version_number += 1
        db.commit()
        n = db.scalar(
            select(func.count())
            .select_from(ResearchDatasetMember)
            .where(ResearchDatasetMember.dataset_id == dataset_id)
        )
        print(f"dataset #{dataset_id} members: {n}, payloads refreshed: {refreshed}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    ds_id = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    raise SystemExit(main(ds_id))
