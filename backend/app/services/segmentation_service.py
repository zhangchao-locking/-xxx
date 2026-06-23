import json
import threading
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.ai_segmentation_result import AiSegmentationResult
from app.models.annotation_set import AnnotationSet
from app.models.series import SOURCE_TYPE_US_NATIVE, Series
from app.models.study import Study
from app.models.task import Task
from app.schemas.clinical import AnnotationSetCreate, AnnotationVersionCreate, SegmentationJobCreate
from app.services import annotation_service, artifact_storage, quantification_service
from app.services.inference_adapter import run_segmentation_inference
from app.services.segmentation_errors import SegmentationError
from app.services.us_native_registry import build_image_url


def _enrich_inference_options(
    db: Session,
    study_instance_uid: str,
    series_instance_uid: str | None,
    options: dict,
) -> dict:
    opts = dict(options or {})
    if not series_instance_uid:
        return opts
    row = (
        db.query(Series)
        .join(Study, Series.study_id == Study.id)
        .filter(
            Study.study_instance_uid == study_instance_uid,
            Series.series_instance_uid == series_instance_uid,
        )
        .first()
    )
    if row and row.source_type == SOURCE_TYPE_US_NATIVE:
        opts["input_mode"] = "us_native_image"
        opts["native_image_url"] = build_image_url(study_instance_uid, series_instance_uid)
        opts["platform_api_url"] = get_settings().api_public_url.rstrip("/")
    return opts


def create_job(db: Session, body: SegmentationJobCreate) -> Task:
    task = Task(
        task_type="segmentation",
        status="pending",
        study_instance_uid=body.study_instance_uid,
        series_instance_uid=body.series_instance_uid,
        model_type=body.model_type,
        payload_json=json.dumps(body.options or {}, ensure_ascii=False),
        progress=0,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    threading.Thread(target=_run_job, args=(task.id,), daemon=True).start()
    return task


def _run_job(task_id: int) -> None:
    db = SessionLocal()
    try:
        task = db.get(Task, task_id)
        if not task:
            return
        task.status = "running"
        task.progress = 10
        db.commit()

        options = json.loads(task.payload_json or "{}")
        options = _enrich_inference_options(
            db,
            task.study_instance_uid or "",
            task.series_instance_uid,
            options,
        )
        inference_out = run_segmentation_inference(
            study_instance_uid=task.study_instance_uid or "",
            series_instance_uid=task.series_instance_uid,
            model_type=task.model_type or "default_organ",
            options=options,
        )
        task.progress = 70
        db.commit()

        rel_mask = f"masks/{task_id}.json"
        artifact_storage.save_json(rel_mask, inference_out.get("mask", {}))
        mask_uri = artifact_storage.public_uri(rel_mask)

        ann_set = db.scalars(
            select(AnnotationSet)
            .where(
                AnnotationSet.study_instance_uid == task.study_instance_uid,
                AnnotationSet.series_instance_uid == task.series_instance_uid,
            )
            .limit(1)
        ).first()
        if not ann_set:
            ann_set = annotation_service.create_set(
                db,
                AnnotationSetCreate(
                    study_instance_uid=task.study_instance_uid or "",
                    series_instance_uid=task.series_instance_uid,
                    name="AI 分割标注集",
                ),
            )

        metrics = dict(inference_out.get("metrics") or {})
        if inference_out.get("report_summary"):
            metrics["report_summary"] = inference_out["report_summary"]
        if inference_out.get("detector_summary"):
            metrics["detector_summary"] = inference_out["detector_summary"]

        version = annotation_service.create_version(
            db,
            ann_set.id,
            AnnotationVersionCreate(
                payload=inference_out.get("overlay", {}),
                source="ai",
                status="active",
                metrics=metrics,
                change_note=f"AI task {task_id}",
            ),
        )

        result_row = AiSegmentationResult(
            task_id=task.id,
            study_instance_uid=task.study_instance_uid or "",
            series_instance_uid=task.series_instance_uid,
            model_type=task.model_type,
            mask_storage_uri=mask_uri,
            overlay_json=json.dumps(inference_out.get("overlay", {}), ensure_ascii=False),
            metrics_json=json.dumps(metrics, ensure_ascii=False),
            annotation_version_id=version.id,
        )
        db.add(result_row)

        quantification_service.save_quantification(
            db,
            task_id=task.id,
            annotation_version_id=version.id,
            study_instance_uid=task.study_instance_uid or "",
            series_instance_uid=task.series_instance_uid,
            model_type=task.model_type or "default_organ",
            overlay=inference_out.get("overlay", {}),
            metrics=metrics,
        )

        task.status = "completed"
        task.progress = 100
        task.completed_at = datetime.now(timezone.utc)
        result_payload: dict = {
            "annotation_version_id": version.id,
            "annotation_set_id": ann_set.id,
            "mask_storage_uri": mask_uri,
            "metrics": inference_out.get("metrics"),
        }
        dicom_seg = inference_out.get("dicom_seg") or (
            (inference_out.get("mask") or {}).get("dicom_seg")
            if isinstance(inference_out.get("mask"), dict)
            else None
        )
        if dicom_seg:
            result_payload["dicom_seg"] = dicom_seg
        if inference_out.get("display_hints"):
            result_payload["display_hints"] = inference_out["display_hints"]
        task.result_json = json.dumps(result_payload, ensure_ascii=False)
        db.commit()
    except SegmentationError as exc:
        task = db.get(Task, task_id)
        if task:
            task.status = "failed"
            task.error_message = f"[{exc.error_kind}] {exc}"[:2000]
            task.result_json = json.dumps(exc.to_dict(), ensure_ascii=False)
            db.commit()
    except Exception as exc:
        task = db.get(Task, task_id)
        if task:
            task.status = "failed"
            task.error_message = str(exc)[:2000]
            db.commit()
    finally:
        db.close()


def get_task(db: Session, task_id: int) -> Task | None:
    return db.get(Task, task_id)


def get_result_for_task(db: Session, task_id: int) -> AiSegmentationResult | None:
    return db.scalars(select(AiSegmentationResult).where(AiSegmentationResult.task_id == task_id)).first()