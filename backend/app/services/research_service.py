import json
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.research_auth import ResearchPrincipal
from app.models.ai_segmentation_result import AiSegmentationResult
from app.models.annotation_set import AnnotationSet
from app.models.annotation_version import AnnotationVersion
from app.models.patient import Patient
from app.models.research_dataset import ResearchDataset
from app.models.research_dataset_member import ResearchDatasetMember
from app.models.report_document import ReportDocument
from app.models.study import Study
from app.services import research_anonymization


def _loads_list(s: str | None) -> list:
    if not s:
        return []
    return json.loads(s)


def search_cases(
    db: Session,
    modality: str | None = None,
    has_ai: bool | None = None,
    has_annotation: bool | None = None,
    limit: int = 100,
) -> list[dict]:
    q = select(Study).join(Patient, Study.patient_id == Patient.id)
    if modality:
        q = q.where(Study.modalities.ilike(f"%{modality}%"))
    studies = list(db.scalars(q.limit(limit)).all())
    out = []
    for s in studies:
        p = db.get(Patient, s.patient_id)
        ann_count = db.scalar(
            select(func.count(AnnotationVersion.id))
            .join(AnnotationSet, AnnotationVersion.annotation_set_id == AnnotationSet.id)
            .where(AnnotationSet.study_instance_uid == s.study_instance_uid)
        )
        ai_count = db.scalar(
            select(func.count(AiSegmentationResult.id)).where(
                AiSegmentationResult.study_instance_uid == s.study_instance_uid
            )
        )
        if has_ai and not ai_count:
            continue
        if has_annotation and not ann_count:
            continue
        rep = db.scalars(
            select(ReportDocument).where(ReportDocument.study_instance_uid == s.study_instance_uid).limit(1)
        ).first()
        out.append(
            {
                "study_instance_uid": s.study_instance_uid,
                "study_date": s.study_date,
                "modalities": s.modalities,
                "study_description": s.study_description,
                "patient_id": p.patient_id if p else None,
                "annotation_version_count": int(ann_count or 0),
                "ai_result_count": int(ai_count or 0),
                "has_report": rep is not None,
            }
        )
    return out


def create_dataset(
    db: Session,
    principal: ResearchPrincipal,
    name: str,
    description: str | None,
    source: str,
    filter_criteria: dict | None,
) -> ResearchDataset:
    code = f"DS-{uuid.uuid4().hex[:8].upper()}"
    row = ResearchDataset(
        code=code,
        name=name,
        description=description,
        source=source,
        filter_criteria_json=json.dumps(filter_criteria or {}, ensure_ascii=False),
        created_by_user_id=principal.user_id,
        status="draft",
        anonymization_policy="standard_pseudonym",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_datasets(db: Session) -> list[ResearchDataset]:
    return list(db.scalars(select(ResearchDataset).order_by(ResearchDataset.id.desc())).all())


def get_dataset(db: Session, dataset_id: int) -> ResearchDataset | None:
    return db.get(ResearchDataset, dataset_id)


def dataset_stats(db: Session, dataset_id: int) -> dict:
    n = db.scalar(
        select(func.count(ResearchDatasetMember.id)).where(ResearchDatasetMember.dataset_id == dataset_id)
    )
    return {"sample_count": int(n or 0)}


def add_members(
    db: Session,
    dataset_id: int,
    study_uids: list[str],
    apply_anonymization: bool = True,
) -> int:
    ds = get_dataset(db, dataset_id)
    if not ds:
        raise ValueError("dataset not found")
    added = 0
    for uid in study_uids:
        exists = db.scalars(
            select(ResearchDatasetMember).where(
                ResearchDatasetMember.dataset_id == dataset_id,
                ResearchDatasetMember.study_instance_uid == uid,
            )
        ).first()
        if exists:
            continue
        study = db.scalars(select(Study).where(Study.study_instance_uid == uid)).first()
        patient = db.get(Patient, study.patient_id) if study else None
        ann_ids = []
        ai_ids = []
        ann_metrics = []
        ai_metrics = []
        modality = None
        if study:
            if study.modalities:
                modality = study.modalities.split(",")[0].strip().upper()
            else:
                suid = (study.study_instance_uid or "").upper()
                if ".US.NATIVE." in suid:
                    modality = "US"
                elif "BRATS" in suid:
                    modality = "MR"
                else:
                    modality = "CT"
            for v in db.scalars(
                select(AnnotationVersion)
                .join(AnnotationSet, AnnotationVersion.annotation_set_id == AnnotationSet.id)
                .where(AnnotationSet.study_instance_uid == uid)
            ).all():
                ann_ids.append(v.id)
                if v.metrics_json:
                    ann_metrics.append(json.loads(v.metrics_json))
            for r in db.scalars(
                select(AiSegmentationResult).where(AiSegmentationResult.study_instance_uid == uid)
            ).all():
                ai_ids.append(r.id)
                if r.metrics_json:
                    ai_metrics.append(json.loads(r.metrics_json))
        rep = db.scalars(select(ReportDocument).where(ReportDocument.study_instance_uid == uid).limit(1)).first()
        anon = None
        if apply_anonymization:
            proxies = {
                "has_ai_segmentation": 1 if ai_metrics else 0,
                "modality_group": modality or "CT",
            }
            anon = research_anonymization.dumps_payload(
                research_anonymization.build_member_anonymized_payload(
                    uid,
                    patient.patient_id if patient else None,
                    ann_metrics,
                    ai_metrics,
                    modality=modality,
                    platform_proxies=proxies,
                    label_status="unavailable",
                    outcome_label=None,
                )
            )
        member = ResearchDatasetMember(
            dataset_id=dataset_id,
            study_instance_uid=uid,
            patient_id_snapshot=patient.patient_id if patient else None,
            annotation_version_ids_json=json.dumps(ann_ids),
            ai_result_ids_json=json.dumps(ai_ids),
            report_id=rep.id if rep else None,
            anonymized_payload_json=anon,
            provenance_json=json.dumps({"source": ds.source, "added_by_research": True}, ensure_ascii=False),
        )
        db.add(member)
        added += 1
    if added:
        ds.version_number += 1
        ds.status = "active"
    db.commit()
    return added


def list_members(db: Session, dataset_id: int) -> list[dict]:
    rows = db.scalars(
        select(ResearchDatasetMember).where(ResearchDatasetMember.dataset_id == dataset_id)
    ).all()
    out = []
    for m in rows:
        out.append(
            {
                "id": m.id,
                "study_instance_uid": m.study_instance_uid,
                "annotation_version_ids": _loads_list(m.annotation_version_ids_json),
                "ai_result_ids": _loads_list(m.ai_result_ids_json),
                "report_id": m.report_id,
                "has_anonymized_payload": bool(m.anonymized_payload_json),
                "added_at": m.added_at,
                "provenance": json.loads(m.provenance_json) if m.provenance_json else None,
            }
        )
    return out


def study_research_view(db: Session, study_uid: str) -> dict:
    """Aggregated clinical artifacts for research (with field classification)."""
    study = db.scalars(select(Study).where(Study.study_instance_uid == study_uid)).first()
    patient = db.get(Patient, study.patient_id) if study else None
    annotations = []
    for v in db.scalars(
        select(AnnotationVersion)
        .join(AnnotationSet, AnnotationVersion.annotation_set_id == AnnotationSet.id)
        .where(AnnotationSet.study_instance_uid == study_uid)
    ).all():
        annotations.append(
            {
                "id": v.id,
                "source": v.source,
                "metrics": json.loads(v.metrics_json) if v.metrics_json else None,
                "payload_available": bool(v.payload_json),
            }
        )
    ai_results = []
    for r in db.scalars(select(AiSegmentationResult).where(AiSegmentationResult.study_instance_uid == study_uid)).all():
        ai_results.append(
            {
                "id": r.id,
                "model_type": r.model_type,
                "metrics": json.loads(r.metrics_json) if r.metrics_json else None,
                "annotation_version_id": r.annotation_version_id,
            }
        )
    reports = []
    for doc in db.scalars(select(ReportDocument).where(ReportDocument.study_instance_uid == study_uid)).all():
        reports.append({"id": doc.id, "status": doc.status, "has_structured": bool(doc.structured_input_json)})
    return {
        "study_instance_uid": study_uid,
        "field_policy": {
            "research_safe": ["metrics", "modalities", "study_date", "annotation.source", "model_type"],
            "requires_anonymization": ["patient_id", "patient_name", "accession_number"],
            "clinical_only": ["content_html", "patient_sync_status"],
        },
        "patient_id": patient.patient_id if patient else None,
        "annotations": annotations,
        "ai_results": ai_results,
        "reports": reports,
    }