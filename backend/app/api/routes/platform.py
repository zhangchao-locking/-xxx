"""Platform ops: task center, config snapshot (admin/dev)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.research_auth import ResearchPrincipal, require_research_role
from app.services import task_center_service

router = APIRouter(prefix="/api/platform", tags=["platform"])


@router.get("/tasks")
def list_platform_tasks(
    taskType: str | None = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("lead")),
):
    return task_center_service.list_tasks(db, taskType, min(limit, 200))


@router.get("/config-snapshot")
def config_snapshot(_: ResearchPrincipal = Depends(require_research_role("admin"))):
    s = get_settings()
    return {
        "auth_mode": s.auth_mode,
        "api_public_url": s.api_public_url,
        "ohif_viewer_base_url": s.ohif_viewer_base_url,
        "orthanc_url": s.orthanc_url,
        "database_url_redacted": s.database_url.split("@")[-1] if "@" in s.database_url else "configured",
        "segmentation_service_url": s.segmentation_service_url or None,
        "segmentation_fallback_stub": s.segmentation_fallback_stub,
        "report_llm_url": s.report_llm_url or None,
        "report_fallback_rules": s.report_fallback_rules,
        "patient_sync_worker_enabled": s.patient_sync_worker_enabled,
        "patient_portal_webhook_url": s.patient_portal_webhook_url or None,
        "feature_extraction_service_url": s.feature_extraction_service_url or None,
        "literature_service_url": s.literature_service_url or None,
        "paper_generation_service_url": s.paper_generation_service_url or None,
    }