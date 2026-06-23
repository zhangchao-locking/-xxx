import numpy as np

# highdicom 0.4.0 compares dtypes to np.bool (removed in NumPy 1.24+)
setattr(np, "bool", np.bool_)
setattr(np, "float", float)
setattr(np, "int", int)

import logging
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import get_settings
from orthanc_client import OrthancClient
from result_parser import generate_mock_results

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SegmentRequest(BaseModel):
    study_instance_uid: str
    series_instance_uid: Optional[str] = None
    model_type: str = "default_organ"
    options: Optional[dict[str, Any]] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    Path(settings.work_dir).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="Medical Imaging Segmentation Service", lifespan=lifespan)
settings = get_settings()

from mv_routes import router as mv_router  # noqa: E402 — isolated MRI MV, not CT

app.include_router(mv_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/v1/algorithms")
async def list_algorithms():
    """Read-only algorithm registry (platform workbench P1)."""
    from registry import all_entries, raw_row

    def _algo_row(e):
        row = {
            "model_type": e.model_type,
            "modality": e.modality,
            "engine": e.engine,
            "adapter": e.adapter,
            "enabled": e.enabled,
            "description": e.description,
            "body_part": e.body_part,
            "task_type": e.task_type,
            "labels": list(e.labels),
            "model_dir": e.model_dir or None,
        }
        raw = raw_row(e.model_type) or {}
        if raw.get("runner_mode"):
            row["runner_mode"] = raw["runner_mode"]
        if e.model_type == "brain_lesion_demo":
            from adapters.brain_lesion_adapter import resolve_model_dir, weights_ready

            p, path_str = resolve_model_dir(e, raw)
            row["weights_ready"] = weights_ready(p)
            row["runner_mode"] = "real" if row["weights_ready"] else raw.get("runner_mode", "demo_fallback")
        if e.model_type in ("us_thyroid_tn3k_nnunet", "us_thyroid_tn3k_mkunet"):
            from us_tn3k.us_tn3k_loader import weights_status

            seg = raw.get("segmenter") or ("mkunet" if "mkunet" in e.model_type else "nnunet")
            st = weights_status(seg)
            row["weights_ready"] = st.get("weights_ready", False)
            row["segmenter"] = seg
            if st.get("error"):
                row["weights_error"] = st["error"]
        return row

    return {
        "algorithms": [_algo_row(e) for e in all_entries() if e.enabled]
    }


@app.get("/health")
async def health_check():
    from segmentator import resolve_totalsegmentator_cli

    s = get_settings()
    cli_path = s.totals_segmentator_cli or "TotalSegmentator"
    resolved_cli = resolve_totalsegmentator_cli(cli_path) if s.totals_segmentator_backend == "cli" else None
    cli_ok = Path(resolved_cli).is_file() if resolved_cli else None
    return {
        "status": "ok",
        "service": "segmentation",
        "mode": s.inference_mode,
        "backend": s.totals_segmentator_backend,
        "allow_fallback_to_mock": s.allow_fallback_to_mock,
        "cli_on_path": cli_ok,
        "cli_resolved": resolved_cli,
        "orthanc_url": s.orthanc_url,
    }


def _run_real_segment(request: SegmentRequest) -> dict:
    """CT via ct_adapter; MRI via registry + mri_adapter (P1 engine)."""
    from adapters import dispatch_by_model_type

    orthanc = OrthancClient()
    return dispatch_by_model_type(
        orthanc,
        request.study_instance_uid,
        request.series_instance_uid,
        request.model_type,
        request.options,
    )


@app.post("/v1/segment")
async def segment(request: SegmentRequest):
    s = get_settings()

    if s.inference_mode == "mock":
        return generate_mock_results(
            request.study_instance_uid,
            request.series_instance_uid,
            model_type=request.model_type,
        )

    try:
        return _run_real_segment(request)
    except Exception as exc:
        logger.exception("Real segmentation failed: %s", exc)
        if s.inference_mode == "auto" and s.allow_fallback_to_mock:
            out = generate_mock_results(
                request.study_instance_uid,
                request.series_instance_uid,
                model_type=request.model_type,
            )
            out["metrics"]["source"] = "mock"
            out["metrics"]["fallback_reason"] = str(exc)[:500]
            return out
        from errors import error_detail

        raise HTTPException(status_code=500, detail=error_detail(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("main:app", host=s.service_host, port=s.service_port, reload=False)