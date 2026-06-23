"""MRI MV (NIfTI) routes — isolated from CT Orthanc /v1/segment."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from mri_result_builder import build_mri_response
from mri_runner import run_mri_segmentation_from_nifti
from registry import resolve

router = APIRouter(prefix="/v1/mv", tags=["mri-mv"])


class MriMvSegmentRequest(BaseModel):
    """BraTS-style MV validation — local NIfTI paths only."""

    flair_nifti_path: str = Field(..., description="Absolute path to FLAIR .nii.gz (server-side)")
    label_nifti_path: Optional[str] = Field(
        None,
        description="Optional BraTS seg .nii.gz (labels 1/2/4) for reference-based MV",
    )
    model_type: str = "mri_brain_flair_3d"
    study_instance_uid: str = "mv.brats.sample.001"
    series_instance_uid: Optional[str] = "mv.brats.flair.series.001"
    options: Optional[dict[str, Any]] = None


@router.post("/mri-segment")
async def mri_mv_segment(body: MriMvSegmentRequest) -> dict[str, Any]:
    entry = resolve(body.model_type)
    if entry is None or entry.modality.upper() not in ("MR", "MRI"):
        raise HTTPException(status_code=400, detail=f"Unknown or non-MRI model_type: {body.model_type}")

    flair = Path(body.flair_nifti_path)
    if not flair.is_file():
        raise HTTPException(status_code=400, detail=f"FLAIR NIfTI not found on server: {flair}")

    import tempfile

    opts = dict(body.options or {})
    if body.label_nifti_path:
        opts["label_nifti_path"] = body.label_nifti_path

    out_dir = Path(tempfile.mkdtemp(prefix="mri_mv_out_"))
    try:
        _, meta = run_mri_segmentation_from_nifti(
            flair,
            out_dir,
            model_type=body.model_type,
            engine=entry.engine,
            options=opts,
        )
        source = "brats_label_reference_mv" if meta.get("inference_method") == "brats_label_reference_mv" else "mri_mv_otsu_processing"
        result = build_mri_response(
            out_dir,
            study_instance_uid=body.study_instance_uid,
            series_instance_uid=body.series_instance_uid,
            model_type=body.model_type,
            source=source,
            engine=entry.engine,
            input_nifti_path=str(flair),
            validation_phase="mv_nifti",
            inference_method=meta.get("inference_method", ""),
            extra_metrics={
                "preprocessing": {
                    "shape": meta.get("shape"),
                    "spacing_mm": meta.get("spacing_mm"),
                    "intensity_raw": meta.get("intensity_raw"),
                },
                "mv_note": meta.get("note"),
            },
        )
        result["metrics"]["source"] = source
        return result
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)[:800]) from exc