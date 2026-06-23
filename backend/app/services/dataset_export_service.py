"""Export dataset manifest for Camyla / paper runners."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_dataset_member import ResearchDatasetMember
from app.services import research_service


def export_dataset_manifest(db: Session, dataset_id: int) -> dict:
    dataset = research_service.get_dataset(db, dataset_id)
    if not dataset:
        raise ValueError("dataset not found")

    members = db.scalars(
        select(ResearchDatasetMember).where(ResearchDatasetMember.dataset_id == dataset_id)
    ).all()

    member_rows = []
    feature_summaries = []
    for m in members:
        payload = json.loads(m.anonymized_payload_json or "{}")
        prov = json.loads(m.provenance_json or "{}") if m.provenance_json else {}
        row = {
            "study_instance_uid": m.study_instance_uid,
            "modality": payload.get("modality") or payload.get("primary_modality") or prov.get("task_type"),
            "has_ai_metrics": bool(payload.get("ai_metrics")),
            "has_annotation_metrics": bool(payload.get("annotation_metrics")),
        }
        if prov.get("source_type") == "external_png_segmentation":
            row.update(
                {
                    "sample_id": prov.get("sample_id"),
                    "image_path": prov.get("image_path"),
                    "mask_path": prov.get("mask_path"),
                    "label_type": prov.get("label_type"),
                }
            )
        member_rows.append(row)
        for block in payload.get("ai_metrics") or []:
            if isinstance(block, dict) and block:
                feature_summaries.append({"study_instance_uid": m.study_instance_uid, "metrics": block})

    stats = research_service.dataset_stats(db, dataset_id)
    return {
        "schema": "medimg.research.dataset.manifest.v1",
        "dataset_id": dataset.id,
        "dataset_code": dataset.code,
        "dataset_name": dataset.name,
        "sample_count": stats["sample_count"],
        "members": member_rows,
        "feature_summaries": feature_summaries[:50],
        "literature_refs": [],
    }
