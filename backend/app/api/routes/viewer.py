from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.schemas.viewer import ViewerLaunchResponse
from app.services.viewer_urls import build_bootstrap_config, build_viewer_launch_url

router = APIRouter(prefix="/api/viewer", tags=["viewer"])


def _cors_headers() -> dict:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }


@router.get("/launch", response_model=ViewerLaunchResponse)
def viewer_launch(studyUID: str = Query(..., description="Study Instance UID")):
    settings = get_settings()
    bootstrap_url = f"{settings.api_public_url.rstrip('/')}/api/viewer/bootstrap"
    return ViewerLaunchResponse(
        study_instance_uid=studyUID,
        viewer_url=build_viewer_launch_url(studyUID),
        bootstrap_url=bootstrap_url,
    )


@router.options("/bootstrap")
def viewer_bootstrap_options():
    return JSONResponse(content={}, headers=_cors_headers())


@router.get("/bootstrap")
def viewer_bootstrap():
    return JSONResponse(content=build_bootstrap_config(), headers=_cors_headers())