from fastapi import APIRouter

from app.schemas.features import ExtractRequest, ExtractResponse
from app.services.extractor_pyradiomics import extract_features

router = APIRouter(prefix="/v1", tags=["features"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "feature-service"}


@router.post("/extract", response_model=ExtractResponse)
def extract(body: ExtractRequest):
    result = extract_features(body.study_instance_uid, body.payload, body.options)
    return ExtractResponse(**result)
