"""Research-side Label Studio annotation for PNG benchmark datasets."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.annotation_external_session import AnnotationExternalSession
from app.models.research_dataset_member import ResearchDatasetMember
from app.services import research_service
from app.services.labelstudio_client import create_task, get_labelstudio_client_config
from app.services.labelstudio_payload_adapter import (
    labelstudio_to_platform_annotation_payload,
    platform_context_to_labelstudio_task_payload,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ANNOTATION_EXPORT_ROOT = PROJECT_ROOT / "data" / "annotation_exports"


def _public_base() -> str:
    return (get_settings().api_public_url or "http://127.0.0.1:8002").rstrip("/")


def _ls_base() -> str:
    return (get_settings().label_studio_url or "").strip().rstrip("/")


def _member_provenance(member: ResearchDatasetMember) -> dict:
    if not member.provenance_json:
        return {}
    try:
        return json.loads(member.provenance_json)
    except json.JSONDecodeError:
        return {}


def list_png_samples(db: Session, dataset_id: int) -> list[dict]:
    dataset = research_service.get_dataset(db, dataset_id)
    if not dataset:
        raise ValueError("dataset not found")
    rows = db.scalars(
        select(ResearchDatasetMember).where(ResearchDatasetMember.dataset_id == dataset_id)
    ).all()
    out: list[dict] = []
    for m in rows:
        prov = _member_provenance(m)
        if prov.get("source_type") != "external_png_segmentation" and not prov.get("image_path"):
            continue
        image_rel = prov.get("image_path")
        if not image_rel:
            continue
        image_abs = (PROJECT_ROOT / str(image_rel)).resolve()
        if not image_abs.is_file():
            continue
        out.append(
            {
                "study_instance_uid": m.study_instance_uid,
                "sample_id": prov.get("sample_id") or m.study_instance_uid,
                "image_path": str(image_rel).replace("\\", "/"),
                "mask_path": prov.get("mask_path"),
                "image_url": f"{_public_base()}/api/research/annotation/assets/datasets/{dataset_id}/samples/{quote(m.study_instance_uid, safe='')}/image",
                "member_id": m.id,
            }
        )
    return out


def resolve_image_path(db: Session, dataset_id: int, study_instance_uid: str) -> Path:
    row = db.scalars(
        select(ResearchDatasetMember).where(
            ResearchDatasetMember.dataset_id == dataset_id,
            ResearchDatasetMember.study_instance_uid == study_instance_uid,
        )
    ).first()
    if not row:
        raise FileNotFoundError("sample not in dataset")
    prov = _member_provenance(row)
    rel = prov.get("image_path")
    if not rel:
        raise FileNotFoundError("no image_path in provenance")
    path = (PROJECT_ROOT / str(rel)).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"image missing: {path}")
    return path


def launch_dataset_annotation(
    db: Session,
    dataset_id: int,
    *,
    study_instance_uid: str | None = None,
    created_by_user_id: int | None = None,
) -> dict:
    samples = list_png_samples(db, dataset_id)
    if not samples:
        raise ValueError("no PNG samples with image_path in dataset")
    sample = samples[0]
    if study_instance_uid:
        matched = next((s for s in samples if s["study_instance_uid"] == study_instance_uid), None)
        if not matched:
            raise ValueError(f"sample {study_instance_uid} not found in dataset")
        sample = matched

    ls_cfg = get_labelstudio_client_config()
    ctx: dict = {
        "research": {
            "dataset_id": dataset_id,
            "sample_id": sample["sample_id"],
            "image_path": sample["image_path"],
            "mask_path": sample.get("mask_path"),
            "image_url": sample["image_url"],
        },
        "launch_mode": "degraded",
    }
    row = AnnotationExternalSession(
        external_system="labelstudio",
        study_instance_uid=sample["study_instance_uid"],
        series_instance_uid=None,
        annotation_set_id=None,
        annotation_version_id=None,
        prelabel_version_id=None,
        source_page="research_dataset",
        status="launched",
        created_by_user_id=created_by_user_id,
        context_json=json.dumps(ctx, ensure_ascii=False),
    )
    db.add(row)
    db.flush()

    task_payload = platform_context_to_labelstudio_task_payload(
        study_instance_uid=sample["study_instance_uid"],
        series_instance_uid=None,
        medimg_session=row.id,
        annotation_set_id=None,
        annotation_version_id=None,
        prelabel_payload=None,
        source_page="research_dataset",
        external_project_id=ls_cfg.project_id,
    )
    task_payload["data"]["image"] = sample["image_url"]
    task_payload["data"]["dataset_id"] = dataset_id
    task_payload["data"]["sample_id"] = sample["sample_id"]
    if sample.get("mask_path"):
        task_payload["data"]["reference_mask_path"] = sample["mask_path"]

    create_result = create_task(task_payload, config=ls_cfg)
    ctx["task"] = {
        "task_payload_prepared": True,
        "task_created": create_result.created,
        "launch_mode": create_result.mode,
        "external_task_id": create_result.external_task_id,
        "external_project_id": create_result.external_project_id or ls_cfg.project_id,
        "task_error": create_result.error,
    }
    row.context_json = json.dumps(ctx, ensure_ascii=False)

    launch_url = None
    base = _ls_base()
    if base:
        if create_result.external_task_id and ls_cfg.project_id:
            launch_url = f"{base}/projects/{ls_cfg.project_id}/data?task={create_result.external_task_id}&medimg_session={row.id}"
        else:
            launch_url = (
                f"{base}/?medimg_session={row.id}&datasetId={dataset_id}"
                f"&studyUID={quote(sample['study_instance_uid'], safe='')}"
            )
    row.launch_url = launch_url
    db.commit()
    db.refresh(row)

    return {
        "schema": "medimg.research.annotation.job.v1",
        "session_id": row.id,
        "status": row.status,
        "dataset_id": dataset_id,
        "study_instance_uid": sample["study_instance_uid"],
        "sample_id": sample["sample_id"],
        "launch_url": launch_url,
        "label_studio_configured": bool(base),
        "external_task_id": create_result.external_task_id,
        "task_created": create_result.created,
        "task_error": create_result.error,
        "sample_count": len(samples),
    }


def get_session(db: Session, session_id: int) -> dict:
    row = db.get(AnnotationExternalSession, session_id)
    if not row:
        raise ValueError("session not found")
    ctx = json.loads(row.context_json or "{}")
    research = ctx.get("research") if isinstance(ctx.get("research"), dict) else {}
    task = ctx.get("task") if isinstance(ctx.get("task"), dict) else {}
    return {
        "schema": "medimg.research.annotation.job.v1",
        "session_id": row.id,
        "status": row.status,
        "dataset_id": research.get("dataset_id"),
        "study_instance_uid": row.study_instance_uid,
        "launch_url": row.launch_url,
        "label_studio_configured": bool(_ls_base()),
        "external_task_id": task.get("external_task_id"),
        "imported_version_id": row.imported_version_id,
        "last_error": row.last_error,
        "research_context": research,
        "task": task,
    }


def import_session_to_provenance(
    db: Session,
    session_id: int,
    payload: dict | None = None,
) -> dict:
    row = db.get(AnnotationExternalSession, session_id)
    if not row:
        raise ValueError("session not found")
    if row.source_page != "research_dataset":
        raise ValueError("not a research_dataset annotation session")
    if row.status == "imported":
        raise ValueError("already imported")

    ctx = json.loads(row.context_json or "{}")
    research = ctx.get("research") or {}
    dataset_id = research.get("dataset_id")
    if not dataset_id:
        raise ValueError("dataset_id missing in session context")

    member = db.scalars(
        select(ResearchDatasetMember).where(
            ResearchDatasetMember.dataset_id == dataset_id,
            ResearchDatasetMember.study_instance_uid == row.study_instance_uid,
        )
    ).first()
    if not member:
        raise ValueError("dataset member not found")

    import_body = payload or {"results": [], "format": "medimg.labelstudio.v1"}
    platform_payload, metrics = labelstudio_to_platform_annotation_payload(
        import_body,
        study_instance_uid=row.study_instance_uid,
        series_instance_uid=None,
        session_id=row.id,
        external_task_id=(ctx.get("task") or {}).get("external_task_id"),
        external_project_id=(ctx.get("task") or {}).get("external_project_id"),
    )

    export_dir = ANNOTATION_EXPORT_ROOT / f"session_{session_id}"
    export_dir.mkdir(parents=True, exist_ok=True)
    export_path = export_dir / "import_payload.json"
    export_path.write_text(json.dumps(platform_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    prov = _member_provenance(member)
    prov["label_studio_session_id"] = session_id
    prov["label_studio_imported_at"] = datetime.now(timezone.utc).isoformat()
    prov["annotation_import_path"] = str(export_path.relative_to(PROJECT_ROOT)).replace("\\", "/")
    prov["annotation_region_count"] = metrics.get("region_count") if metrics else len(platform_payload.get("regions") or [])
    prov["annotation_source"] = "labelstudio_research_import"
    member.provenance_json = json.dumps(prov, ensure_ascii=False)

    row.status = "imported"
    row.last_error = None
    ctx["import"] = {
        "export_path": prov["annotation_import_path"],
        "region_count": prov.get("annotation_region_count"),
        "imported_at": prov["label_studio_imported_at"],
    }
    row.context_json = json.dumps(ctx, ensure_ascii=False)
    db.commit()

    return {
        "schema": "medimg.research.annotation.import.v1",
        "session_id": session_id,
        "status": row.status,
        "dataset_id": dataset_id,
        "study_instance_uid": row.study_instance_uid,
        "export_path": prov["annotation_import_path"],
        "region_count": prov.get("annotation_region_count"),
    }


def list_dataset_annotation_sessions(db: Session, dataset_id: int) -> list[dict]:
    rows = db.scalars(
        select(AnnotationExternalSession)
        .where(AnnotationExternalSession.source_page == "research_dataset")
        .order_by(desc(AnnotationExternalSession.id))
    ).all()
    out = []
    for row in rows:
        ctx = json.loads(row.context_json or "{}")
        research = ctx.get("research") or {}
        if research.get("dataset_id") != dataset_id:
            continue
        out.append(get_session(db, row.id))
    return out
