"""US native 2D image API — platform workflow, not OHIF/DICOM."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.clinical_auth import ClinicalPrincipal, get_clinical_principal
from app.core.database import get_db
from app.schemas.study_worklist import UsNativeStudyOut
from app.services.us_native_registry import (
    ensure_samples_registered,
    get_native_image_file,
    list_native_studies,
    sample_to_out,
    find_sample_entry,
)

router = APIRouter(prefix="/api/clinical", tags=["us-native"])


@router.get("/us-studies", response_model=list[UsNativeStudyOut])
def list_us_native_studies(
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    ensure_samples_registered(db)
    return list_native_studies()


@router.get("/us-studies/{study_uid}/{series_uid}", response_model=UsNativeStudyOut)
def get_us_native_study(
    study_uid: str,
    series_uid: str,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    ensure_samples_registered(db)
    entry = find_sample_entry(study_uid, series_uid)
    if not entry:
        raise HTTPException(404, "US native study/series not found")
    row = sample_to_out(entry)
    if not row:
        raise HTTPException(404, "US native image file missing")
    return row


@router.get("/us-images/{study_uid}/{series_uid}")
def serve_us_native_image(
    study_uid: str,
    series_uid: str,
    db: Session = Depends(get_db),
):
    """Static image bytes for native US viewer and inference input."""
    ensure_samples_registered(db)
    path = get_native_image_file(study_uid, series_uid)
    if not path:
        raise HTTPException(404, "US native image not found")
    suffix = path.suffix.lower()
    media = "image/jpeg"
    if suffix == ".png":
        media = "image/png"
    return FileResponse(path, media_type=media)
