from fastapi import APIRouter

from app.api.routes import (
    auth,
    clinical,
    patient,
    platform,
    research,
    dicom_web_proxy,
    health,
    orthanc,
    studies,
    study_series,
    us_native,
    viewer,
    wado_proxy,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(platform.router)
api_router.include_router(orthanc.router)
api_router.include_router(studies.router)
api_router.include_router(study_series.router)
api_router.include_router(us_native.router)
api_router.include_router(viewer.router)
api_router.include_router(dicom_web_proxy.router)
api_router.include_router(wado_proxy.router)
api_router.include_router(clinical.router)
api_router.include_router(patient.router)
api_router.include_router(research.router)