import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.core.clinical_auth import ClinicalPrincipal, get_clinical_principal, require_role
from app.core.database import get_db
from app.schemas.clinical import (
    AnnotationExternalImportRequest,
    AnnotationExternalImportResponse,
    AnnotationExternalLaunchRequest,
    AnnotationExternalLaunchResponse,
    AnnotationExternalSessionSummary,
    LabelStudioWebhookRequest,
    AnnotationSetCreate,
    AnnotationSetOut,
    AnnotationVersionCreate,
    AnnotationVersionOut,
    AnnotationVersionUpdate,
    ReportAnnotationRecommendOut,
    ReportRegenerationHintOut,
    ReportDocumentOut,
    SegmentationAlgorithmsResponse,
    ReportGenerateRequest,
    ReportReviewRequest,
    ReportUpdateRequest,
    SegmentationJobCreate,
    SegmentationResultOut,
    QuantificationOut,
    TaskOut,
)
from app.services import annotation_service, patient_sync_service, quantification_service, report_service, segmentation_service
from app.services import annotation_external_service
from app.services.segmentation_errors import parse_stored_error

router = APIRouter(prefix="/api/clinical", tags=["clinical"])


def _task_out(task) -> TaskOut:
    result = json.loads(task.result_json) if task.result_json else None
    err = parse_stored_error(task.error_message, result if task.status == "failed" else None)
    error_kind = err.get("error_kind")
    if not error_kind and task.status == "failed" and task.error_message:
        from app.services.segmentation_errors import classify_message

        error_kind = classify_message(task.error_message)
    return TaskOut(
        id=task.id,
        task_type=task.task_type,
        status=task.status,
        study_instance_uid=task.study_instance_uid,
        series_instance_uid=task.series_instance_uid,
        model_type=task.model_type,
        progress=task.progress,
        error_message=task.error_message,
        error_kind=error_kind,
        user_message=err.get("user_message"),
        result=result,
        created_at=task.created_at,
        updated_at=task.updated_at,
        completed_at=task.completed_at,
    )


@router.get("/annotations/active-bundle")
def get_active_annotation_bundle(
    studyUID: str = Query(...),
    seriesUID: str | None = Query(None),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    return annotation_service.get_active_annotation_bundle(db, studyUID, seriesUID)


@router.get("/annotation-sets", response_model=list[AnnotationSetOut])
def list_annotation_sets(
    studyUID: str = Query(...),
    seriesUID: str | None = Query(None),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    rows = annotation_service.list_sets(db, studyUID, seriesUID)
    out = []
    for r in rows:
        out.append(
            AnnotationSetOut(
                id=r.id,
                study_instance_uid=r.study_instance_uid,
                series_instance_uid=r.series_instance_uid,
                name=r.name,
                status=r.status,
                created_by_user_id=r.created_by_user_id,
                created_at=r.created_at,
                updated_at=r.updated_at,
                latest_version_number=annotation_service.latest_version_number(db, r.id),
            )
        )
    return out


@router.post("/annotation-sets", response_model=AnnotationSetOut)
def create_annotation_set(
    body: AnnotationSetCreate,
    db: Session = Depends(get_db),
    principal: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    body.created_by_user_id = body.created_by_user_id or principal.user_id
    r = annotation_service.create_set(db, body)
    return AnnotationSetOut(
        id=r.id,
        study_instance_uid=r.study_instance_uid,
        series_instance_uid=r.series_instance_uid,
        name=r.name,
        status=r.status,
        created_by_user_id=r.created_by_user_id,
        created_at=r.created_at,
        updated_at=r.updated_at,
        latest_version_number=0,
    )


@router.get("/annotation-sets/{set_id}/versions", response_model=list[AnnotationVersionOut])
def list_versions(
    set_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    if not annotation_service.get_set(db, set_id):
        raise HTTPException(404, "annotation set not found")
    return [
        AnnotationVersionOut(**annotation_service.version_to_dict(v))
        for v in annotation_service.list_versions(db, set_id)
    ]


@router.post("/annotation-sets/{set_id}/versions", response_model=AnnotationVersionOut)
def create_version(
    set_id: int,
    body: AnnotationVersionCreate,
    db: Session = Depends(get_db),
    principal: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    body.created_by_user_id = body.created_by_user_id or principal.user_id
    try:
        v = annotation_service.create_version(db, set_id, body)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return AnnotationVersionOut(**annotation_service.version_to_dict(v))


@router.patch("/annotation-versions/{version_id}", response_model=AnnotationVersionOut)
def patch_version(
    version_id: int,
    body: AnnotationVersionUpdate,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    try:
        v = annotation_service.update_version(db, version_id, body)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return AnnotationVersionOut(**annotation_service.version_to_dict(v))


@router.post("/annotation-external/launch", response_model=AnnotationExternalLaunchResponse)
def launch_external_annotation(
    body: AnnotationExternalLaunchRequest,
    db: Session = Depends(get_db),
    principal: ClinicalPrincipal = Depends(get_clinical_principal),
):
    if not body.study_instance_uid:
        raise HTTPException(400, "study_instance_uid required")
    return annotation_external_service.launch(
        db, body, created_by_user_id=principal.user_id
    )


@router.post("/annotation-external/import", response_model=AnnotationExternalImportResponse)
def import_external_annotation(
    body: AnnotationExternalImportRequest,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    try:
        return annotation_external_service.import_from_external(db, body)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post(
    "/annotation-external/webhook/labelstudio",
    response_model=AnnotationExternalImportResponse,
)
def labelstudio_webhook(
    body: LabelStudioWebhookRequest,
    db: Session = Depends(get_db),
):
    """External callback (no clinical JWT). Optional LABEL_STUDIO_WEBHOOK_SECRET in body."""
    try:
        return annotation_external_service.handle_labelstudio_webhook(
            db, body.model_dump(exclude_none=True)
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/annotation-external/latest-session", response_model=AnnotationExternalSessionSummary | None)
def get_latest_external_session(
    studyUID: str = Query(..., alias="studyUID"),
    seriesUID: str | None = Query(None, alias="seriesUID"),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    return annotation_external_service.latest_session_for_study(
        db, studyUID, series_instance_uid=seriesUID
    )


@router.get("/segmentation/algorithms", response_model=SegmentationAlgorithmsResponse)
def list_segmentation_algorithms(
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    from app.services.algorithm_catalog_service import list_segmentation_algorithms as _list

    data = _list()
    return SegmentationAlgorithmsResponse(**data)


@router.post("/segmentation/jobs", response_model=TaskOut)
def start_segmentation(
    body: SegmentationJobCreate,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    if not body.study_instance_uid:
        raise HTTPException(400, "study_instance_uid required")
    task = segmentation_service.create_job(db, body)
    return _task_out(task)


@router.get("/segmentation/jobs/{task_id}", response_model=TaskOut)
def get_segmentation_job(
    task_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    task = segmentation_service.get_task(db, task_id)
    if not task:
        raise HTTPException(404, "task not found")
    return _task_out(task)


@router.get("/segmentation/jobs/{task_id}/result", response_model=SegmentationResultOut)
def get_segmentation_result(
    task_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    r = segmentation_service.get_result_for_task(db, task_id)
    if not r:
        raise HTTPException(404, "result not ready")
    return SegmentationResultOut(
        task_id=r.task_id,
        study_instance_uid=r.study_instance_uid,
        series_instance_uid=r.series_instance_uid,
        model_type=r.model_type,
        mask_storage_uri=r.mask_storage_uri,
        overlay=json.loads(r.overlay_json) if r.overlay_json else None,
        metrics=json.loads(r.metrics_json) if r.metrics_json else None,
        annotation_version_id=r.annotation_version_id,
    )


def _quant_out(row) -> QuantificationOut:
    return QuantificationOut(
        id=row.id,
        task_id=row.task_id,
        annotation_version_id=row.annotation_version_id,
        study_instance_uid=row.study_instance_uid,
        series_instance_uid=row.series_instance_uid,
        model_type=row.model_type,
        profile=row.profile,
        metrics=row.metrics,
        regions=row.regions,
        created_at=row.created_at,
    )


@router.get("/quantification/latest", response_model=QuantificationOut)
def get_latest_quantification(
    studyUID: str = Query(...),
    seriesUID: str | None = Query(None),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    row = quantification_service.get_latest(db, studyUID, seriesUID)
    if not row:
        raise HTTPException(404, "quantification not found")
    return _quant_out(row)


@router.get("/quantification/by-task/{task_id}", response_model=QuantificationOut)
def get_quantification_by_task(
    task_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    row = quantification_service.get_by_task(db, task_id)
    if not row:
        raise HTTPException(404, "quantification not found")
    return _quant_out(row)


@router.get("/reports", response_model=list[ReportDocumentOut])
def list_reports(
    studyUID: str = Query(...),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    return [ReportDocumentOut(**report_service.document_to_out(d)) for d in report_service.list_reports(db, studyUID)]


@router.get("/reports/annotation-recommendation", response_model=ReportAnnotationRecommendOut)
def recommend_report_annotations(
    studyUID: str = Query(..., alias="studyUID"),
    seriesUID: str | None = Query(None, alias="seriesUID"),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    from app.services.report_annotation_selection import recommend_annotation_version_ids

    return ReportAnnotationRecommendOut(**recommend_annotation_version_ids(db, studyUID, series_instance_uid=seriesUID))


@router.post("/reports/generate", response_model=ReportDocumentOut)
def generate_report(
    body: ReportGenerateRequest,
    db: Session = Depends(get_db),
    principal: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    body.created_by_user_id = body.created_by_user_id or principal.user_id
    doc = report_service.generate_report(db, body)
    return ReportDocumentOut(**report_service.document_to_out(doc))


@router.get("/reports/{report_id}/regeneration-hint", response_model=ReportRegenerationHintOut)
def report_regeneration_hint(
    report_id: int,
    seriesUID: str | None = Query(None, alias="seriesUID"),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    from app.services.report_regeneration_hint import report_regeneration_hint as _hint

    doc = report_service.get_report(db, report_id)
    if not doc:
        raise HTTPException(404, "report not found")
    return ReportRegenerationHintOut(**_hint(db, doc, series_instance_uid=seriesUID))


@router.get("/reports/{report_id}", response_model=ReportDocumentOut)
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    doc = report_service.get_report(db, report_id)
    if not doc:
        raise HTTPException(404, "report not found")
    return ReportDocumentOut(**report_service.document_to_out(doc))


@router.patch("/reports/{report_id}", response_model=ReportDocumentOut)
def update_report(
    report_id: int,
    body: ReportUpdateRequest,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(require_role("radiologist")),
):
    try:
        doc = report_service.update_report(db, report_id, body)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return ReportDocumentOut(**report_service.document_to_out(doc))


@router.post("/reports/{report_id}/review", response_model=ReportDocumentOut)
def review_report(
    report_id: int,
    body: ReportReviewRequest,
    db: Session = Depends(get_db),
    principal: ClinicalPrincipal = Depends(get_clinical_principal),
):
    from app.core.clinical_auth import ROLE_ORDER

    need = "radiologist" if body.action == "submit" else "reviewer"
    if ROLE_ORDER.get(principal.role, -1) < ROLE_ORDER.get(need, 99):
        raise HTTPException(403, f"role {principal.role} cannot {body.action}")
    body.reviewer_user_id = body.reviewer_user_id or principal.user_id
    try:
        doc = report_service.review_report(db, report_id, body)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return ReportDocumentOut(**report_service.document_to_out(doc))


@router.post("/reports/{report_id}/patient-sync/queue")
def queue_patient_sync(
    report_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(require_role("reviewer")),
):
    try:
        log = patient_sync_service.queue_sync(db, report_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"report_id": report_id, "sync_log_id": log.id, "status": log.status}


@router.post("/reports/{report_id}/patient-sync/complete")
def complete_patient_sync_dev(
    report_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(require_role("admin")),
):
    """Dev/admin: mark report synced after external patient portal ACK."""
    try:
        doc = patient_sync_service.mark_synced(db, report_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return ReportDocumentOut(**report_service.document_to_out(doc))


@router.get("/patient-portal/reports")
def patient_portal_reports(
    patientId: str = Query(...),
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    return patient_sync_service.list_patient_visible_reports(db, patientId)


@router.get("/reports/{report_id}/pdf")
def download_report_pdf(
    report_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    try:
        uri, pdf_bytes = report_service.export_pdf(db, report_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="report-{report_id}.pdf"'},
    )


@router.get("/artifacts/{file_path:path}")
def get_artifact(
    file_path: str,
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    from app.services.artifact_storage import storage_root

    root = storage_root()
    full = (root / file_path).resolve()
    if not str(full).startswith(str(root.resolve())):
        raise HTTPException(403, "invalid path")
    if not full.is_file():
        raise HTTPException(404, "not found")
    return FileResponse(full)