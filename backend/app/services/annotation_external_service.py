"""External annotation (LabelStudio) launch, prelabel resolution, import, webhook."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import urlencode

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.annotation_external_session import AnnotationExternalSession
from app.models.annotation_version import AnnotationVersion
from app.schemas.clinical import (
    AnnotationExternalImportRequest,
    AnnotationExternalImportResponse,
    AnnotationExternalLaunchRequest,
    AnnotationExternalLaunchResponse,
    AnnotationExternalSessionSummary,
    AnnotationVersionCreate,
    LabelStudioTaskInfo,
    PrelabelSummary,
)
from app.services import annotation_service
from app.services.labelstudio_client import (
    build_task_open_url,
    create_task,
    get_labelstudio_client_config,
)
from app.services.labelstudio_payload_adapter import (
    extract_labelstudio_import_payload,
    labelstudio_to_platform_annotation_payload,
    platform_annotation_to_labelstudio_prelabel,
    platform_context_to_labelstudio_task_payload,
    summarize_platform_payload,
)

IMPORTABLE_STATUSES = frozenset({"launched", "failed", "callback_received"})


def _label_studio_base() -> str:
    return (get_settings().label_studio_url or "").strip().rstrip("/")


def _loads_payload(v: AnnotationVersion) -> dict:
    return annotation_service.version_to_dict(v).get("payload") or {}


def resolve_prelabel(
    db: Session,
    *,
    study_instance_uid: str,
    series_instance_uid: str | None = None,
    annotation_set_id: int | None,
    annotation_version_id: int | None,
) -> PrelabelSummary:
    """
    Priority:
    1) Latest AI / ai_corrected version on the target set (or study-wide AI set)
    2) Explicit annotation_version_id if not AI
    3) Latest active version on set
    """
    none = PrelabelSummary(available=False, kind="none")

    def pack(v: AnnotationVersion, kind: str) -> PrelabelSummary:
        platform_payload = _loads_payload(v)
        ls_prelabel = platform_annotation_to_labelstudio_prelabel(
            platform_payload,
            study_instance_uid=study_instance_uid,
            series_instance_uid=series_instance_uid,
            platform_version_id=v.id,
            platform_version_number=v.version_number,
            source=v.source,
        )
        return PrelabelSummary(
            available=True,
            version_id=v.id,
            source=v.source,
            kind=kind,  # type: ignore[arg-type]
            version_number=v.version_number,
            summary=summarize_platform_payload(platform_payload),
            payload=ls_prelabel,
        )

    set_id = annotation_set_id
    if set_id:
        versions = annotation_service.list_versions(db, set_id)
        for v in versions:
            if v.source in ("ai", "ai_corrected"):
                return pack(v, "ai")
        if annotation_version_id:
            row = db.get(AnnotationVersion, annotation_version_id)
            if row and row.annotation_set_id == set_id:
                k = "ai" if row.source in ("ai", "ai_corrected") else "manual"
                return pack(row, k)
        if versions:
            v = versions[0]
            k = "ai" if v.source in ("ai", "ai_corrected") else "manual"
            return pack(v, k)
        return none

    sets = annotation_service.list_sets(db, study_instance_uid, None)
    for s in sets:
        if not (s.name and ("AI" in s.name or "分割" in s.name)):
            continue
        versions = annotation_service.list_versions(db, s.id)
        for v in versions:
            if v.source in ("ai", "ai_corrected"):
                return pack(v, "ai")
    return none


def build_launch_url(
    session_id: int,
    req: AnnotationExternalLaunchRequest,
    *,
    prelabel_available: bool = False,
    external_task_id: str | None = None,
    external_project_id: str | None = None,
) -> str | None:
    base = _label_studio_base()
    if not base:
        return None
    if external_task_id:
        deep = build_task_open_url(
            base,
            external_task_id=external_task_id,
            external_project_id=external_project_id,
        )
        if deep:
            sep = "&" if "?" in deep else "?"
            return f"{deep}{sep}medimg_session={session_id}"
    params: dict[str, str] = {
        "medimg_session": str(session_id),
        "studyUID": req.study_instance_uid,
    }
    if req.series_instance_uid:
        params["seriesUID"] = req.series_instance_uid
    if req.annotation_set_id:
        params["annotationSetId"] = str(req.annotation_set_id)
    if req.annotation_version_id:
        params["annotationVersionId"] = str(req.annotation_version_id)
    if prelabel_available:
        params["prelabel"] = "1"
    if external_task_id:
        params["task"] = str(external_task_id)
    return f"{base}/?{urlencode(params)}"


def launch(
    db: Session,
    body: AnnotationExternalLaunchRequest,
    *,
    created_by_user_id: int | None = None,
) -> AnnotationExternalLaunchResponse:
    prelabel = resolve_prelabel(
        db,
        study_instance_uid=body.study_instance_uid,
        series_instance_uid=body.series_instance_uid,
        annotation_set_id=body.annotation_set_id,
        annotation_version_id=body.annotation_version_id,
    )
    ls_cfg = get_labelstudio_client_config()
    ctx: dict = {
        "prelabel": prelabel.model_dump(),
        "launch": {"source_page": body.source_page or "clinical_workbench"},
    }
    if prelabel.available and prelabel.payload:
        ctx["prelabel_prepared_at"] = datetime.now(timezone.utc).isoformat()

    row = AnnotationExternalSession(
        external_system="labelstudio",
        study_instance_uid=body.study_instance_uid,
        series_instance_uid=body.series_instance_uid,
        annotation_set_id=body.annotation_set_id,
        annotation_version_id=body.annotation_version_id,
        prelabel_version_id=prelabel.version_id,
        source_page=body.source_page or "clinical_workbench",
        status="launched",
        created_by_user_id=created_by_user_id,
        context_json=json.dumps(ctx, ensure_ascii=False),
        prelabel_payload_json=(
            json.dumps(prelabel.payload, ensure_ascii=False) if prelabel.payload else None
        ),
    )
    db.add(row)
    db.flush()

    task_payload = platform_context_to_labelstudio_task_payload(
        study_instance_uid=body.study_instance_uid,
        series_instance_uid=body.series_instance_uid,
        medimg_session=row.id,
        annotation_set_id=body.annotation_set_id,
        annotation_version_id=body.annotation_version_id,
        prelabel_payload=prelabel.payload,
        source_page=body.source_page or "clinical_workbench",
        external_project_id=ls_cfg.project_id,
    )
    ctx["labelstudio_task_payload"] = task_payload
    ctx["task"] = {
        "task_payload_prepared": True,
        "task_created": False,
        "launch_mode": "degraded",
        "external_task_id": None,
        "external_project_id": ls_cfg.project_id,
    }

    create_result = create_task(task_payload, config=ls_cfg)
    if create_result.created and create_result.external_task_id:
        ctx["task"].update(
            {
                "task_created": True,
                "launch_mode": "api",
                "external_task_id": create_result.external_task_id,
                "external_project_id": create_result.external_project_id or ls_cfg.project_id,
            }
        )
    elif create_result.error:
        ctx["task"]["task_error"] = create_result.error
        ctx["task"]["launch_mode"] = create_result.mode

    row.context_json = json.dumps(ctx, ensure_ascii=False)
    task_info = ctx["task"]
    ext_task_id = task_info.get("external_task_id")
    ext_project_id = task_info.get("external_project_id")
    launch_url = build_launch_url(
        row.id,
        body,
        prelabel_available=prelabel.available,
        external_task_id=str(ext_task_id) if ext_task_id else None,
        external_project_id=str(ext_project_id) if ext_project_id else None,
    )
    row.launch_url = launch_url
    db.commit()
    db.refresh(row)

    ls_task = LabelStudioTaskInfo(
        task_payload_prepared=True,
        task_created=bool(task_info.get("task_created")),
        launch_mode=task_info.get("launch_mode") or "degraded",
        external_task_id=task_info.get("external_task_id"),
        external_project_id=task_info.get("external_project_id"),
        task_error=task_info.get("task_error"),
    )
    return AnnotationExternalLaunchResponse(
        session_id=row.id,
        status=row.status,
        launch_url=launch_url,
        label_studio_configured=bool(_label_studio_base()),
        has_prelabel=prelabel.available,
        prelabel_available=prelabel.available,
        prelabel_version_id=prelabel.version_id,
        prelabel_source=prelabel.source,
        prelabel_kind=prelabel.kind,
        prelabel_summary=prelabel.summary,
        prelabel_payload=prelabel.payload,
        prelabel=prelabel,
        labelstudio_task=ls_task,
        external_system=row.external_system,
    )


def import_from_external(
    db: Session,
    body: AnnotationExternalImportRequest,
) -> AnnotationExternalImportResponse:
    session = db.get(AnnotationExternalSession, body.session_id)
    if not session:
        raise ValueError(f"external session #{body.session_id} not found")
    if session.status == "imported":
        raise ValueError(f"session #{session.id} already imported")
    if session.status not in IMPORTABLE_STATUSES:
        raise ValueError(f"session #{session.id} status '{session.status}' cannot import")

    set_id = body.annotation_set_id or session.annotation_set_id
    if not set_id:
        raise ValueError("annotation_set_id missing on session and request")

    try:
        platform_payload, metrics = labelstudio_to_platform_annotation_payload(
            body.payload,
            study_instance_uid=session.study_instance_uid,
            series_instance_uid=session.series_instance_uid,
            session_id=session.id,
            external_task_id=body.external_task_id,
            external_project_id=body.external_project_id,
        )
        note = body.change_note or f"LabelStudio import · session #{session.id}"
        if body.external_task_id:
            note += f" · task {body.external_task_id}"

        ver = annotation_service.create_version(
            db,
            set_id,
            AnnotationVersionCreate(
                payload=platform_payload,
                source=body.source or "imported",
                status="active",
                metrics=metrics,
                change_note=note,
            ),
        )
        session.status = "imported"
        session.imported_version_id = ver.id
        session.last_error = None
        ctx = json.loads(session.context_json or "{}")
        ctx["import"] = {
            "version_id": ver.id,
            "version_number": ver.version_number,
            "external_task_id": body.external_task_id,
            "via": body.via or "import",
        }
        session.context_json = json.dumps(ctx, ensure_ascii=False)
        db.commit()
        db.refresh(session)
        return AnnotationExternalImportResponse(
            session_id=session.id,
            status=session.status,
            annotation_set_id=set_id,
            annotation_version_id=ver.id,
            version_number=ver.version_number,
            source=ver.source,
        )
    except Exception as e:
        session.status = "failed"
        session.last_error = str(e)[:2000]
        db.commit()
        raise ValueError(f"import failed: {e}") from e


def latest_session_for_study(
    db: Session,
    study_instance_uid: str,
    *,
    series_instance_uid: str | None = None,
) -> AnnotationExternalSessionSummary | None:
    q = select(AnnotationExternalSession).where(
        AnnotationExternalSession.study_instance_uid == study_instance_uid
    )
    if series_instance_uid:
        q = q.where(AnnotationExternalSession.series_instance_uid == series_instance_uid)
    row = db.scalars(q.order_by(desc(AnnotationExternalSession.id))).first()
    if not row:
        return None
    ctx = json.loads(row.context_json or "{}")
    pre = ctx.get("prelabel") if isinstance(ctx.get("prelabel"), dict) else {}
    wh = ctx.get("webhook") if isinstance(ctx.get("webhook"), dict) else {}
    task = ctx.get("task") if isinstance(ctx.get("task"), dict) else {}
    return AnnotationExternalSessionSummary(
        session_id=row.id,
        status=row.status,
        prelabel_version_id=row.prelabel_version_id,
        imported_version_id=row.imported_version_id,
        prelabel_available=bool(pre.get("available")) or row.prelabel_version_id is not None,
        prelabel_kind=pre.get("kind") or "none",
        task_payload_prepared=bool(task.get("task_payload_prepared")),
        task_created=bool(task.get("task_created")),
        launch_mode=task.get("launch_mode") or "degraded",
        external_task_id=task.get("external_task_id"),
        external_project_id=task.get("external_project_id"),
        webhook_received_count=int(wh.get("count") or 0),
        last_webhook_at=wh.get("last_at"),
        error_message=row.last_error,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _resolve_session_id(body: dict) -> int | None:
    for key in ("session_id", "medimg_session"):
        val = body.get(key)
        if val is None:
            continue
        try:
            return int(val)
        except (TypeError, ValueError):
            continue
    return None


def handle_labelstudio_webhook(
    db: Session,
    body: dict,
    *,
    webhook_secret: str | None = None,
) -> AnnotationExternalImportResponse:
    settings = get_settings()
    expected = (webhook_secret or settings.label_studio_webhook_secret or "").strip()
    if expected:
        got = (body.get("secret") or body.get("webhook_secret") or "").strip()
        if got != expected:
            raise ValueError("invalid webhook secret")

    sid = _resolve_session_id(body)
    if sid is None:
        raise ValueError("session_id or medimg_session required in webhook body")

    session = db.get(AnnotationExternalSession, sid)
    if not session:
        raise ValueError(f"external session #{sid} not found")

    ctx = json.loads(session.context_json or "{}")
    wh = ctx.get("webhook") if isinstance(ctx.get("webhook"), dict) else {}
    wh["count"] = int(wh.get("count") or 0) + 1
    wh["last_at"] = datetime.now(timezone.utc).isoformat()
    ctx["webhook"] = wh
    session.context_json = json.dumps(ctx, ensure_ascii=False)
    session.status = "callback_received"
    db.commit()

    import_payload = extract_labelstudio_import_payload(body)
    if not import_payload:
        raise ValueError("webhook body has no importable annotation payload")

    ext_task = body.get("external_task_id")
    if not ext_task and isinstance(body.get("task"), dict):
        ext_task = body["task"].get("id")
    if ext_task is None:
        ctx_task = ctx.get("task") if isinstance(ctx.get("task"), dict) else {}
        ext_task = ctx_task.get("external_task_id")
    ext_task = str(ext_task) if ext_task is not None else None
    ctx_task = ctx.get("task") if isinstance(ctx.get("task"), dict) else {}
    ext_project = body.get("external_project_id") or ctx_task.get("external_project_id")

    return import_from_external(
        db,
        AnnotationExternalImportRequest(
            session_id=session.id,
            payload=import_payload,
            change_note=f"LabelStudio webhook · session #{session.id}",
            external_task_id=ext_task,
            external_project_id=str(ext_project) if ext_project else None,
            via="webhook",
        ),
    )