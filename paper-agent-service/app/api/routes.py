from fastapi import APIRouter, HTTPException

from app.schemas.auto_research import AutoResearchJobCreate, AutoResearchJobStatus, AutoResearchResult
from app.schemas.paper import (
    CamylaJobCreate,
    CamylaJobStatus,
    CamylaResult,
    PaperJobCreate,
    PaperJobStatus,
    PaperResult,
)
from app.services.job_store import job_store
from app.services.task_runner import enqueue_camyla_job, enqueue_job

router = APIRouter(prefix="/v1", tags=["paper-agent"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "paper-agent-service"}


@router.post("/paper-jobs", response_model=PaperJobStatus)
def create_paper_job(body: PaperJobCreate):
    job = job_store.create(body.model_dump())
    enqueue_job(job["job_id"])
    return PaperJobStatus(
        job_id=job["job_id"],
        status=job["status"],
        progress=job["progress"],
        dataset_id=body.dataset_id,
        created_at=job["created_at"],
        updated_at=job["updated_at"],
        runner=job["runner"],
    )


@router.get("/paper-jobs/{job_id}", response_model=PaperJobStatus)
def get_paper_job(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return PaperJobStatus(
        job_id=job["job_id"],
        status=job["status"],
        progress=job.get("progress", 0),
        dataset_id=(job.get("payload") or {}).get("dataset_id"),
        error=job.get("error"),
        created_at=job.get("created_at"),
        updated_at=job.get("updated_at"),
        runner=job.get("runner", "stub"),
    )


@router.get("/paper-jobs/{job_id}/result", response_model=PaperResult)
def get_paper_result(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    if job.get("status") != "completed" or not job.get("result"):
        raise HTTPException(409, f"job not ready: status={job.get('status')}")
    return PaperResult(**job["result"])


@router.post("/auto-research-jobs", response_model=AutoResearchJobStatus)
def create_auto_research_job(body: AutoResearchJobCreate):
    payload = body.model_dump()
    payload["runner_type"] = "camyla"
    payload["task_type"] = "auto_research"
    job = job_store.create(payload)
    enqueue_camyla_job(job["job_id"])
    return AutoResearchJobStatus(
        job_id=job["job_id"],
        status=job["status"],
        progress=job["progress"],
        dataset_id=body.dataset_id,
        runner_status="preparing",
        platform_job_id=body.platform_job_id,
    )


@router.get("/auto-research-jobs/{job_id}", response_model=AutoResearchJobStatus)
def get_auto_research_job(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return AutoResearchJobStatus(
        job_id=job["job_id"],
        status=job["status"],
        progress=job.get("progress", 0),
        dataset_id=(job.get("payload") or {}).get("dataset_id"),
        runner_status=job.get("runner_status") or "unknown",
        error=job.get("error"),
        platform_job_id=(job.get("payload") or {}).get("platform_job_id"),
    )


@router.get("/auto-research-jobs/{job_id}/result", response_model=AutoResearchResult)
def get_auto_research_result(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    if not job.get("result"):
        raise HTTPException(409, f"result not available: status={job.get('status')}")
    return AutoResearchResult(**job["result"])


@router.post("/camyla-jobs", response_model=CamylaJobStatus)
def create_camyla_job(body: CamylaJobCreate):
    payload = body.model_dump()
    payload["runner_type"] = "camyla"
    job = job_store.create(payload)
    enqueue_camyla_job(job["job_id"])
    return CamylaJobStatus(
        job_id=job["job_id"],
        status=job["status"],
        progress=job["progress"],
        dataset_id=body.dataset_id,
        runner_status="camyla",
    )


@router.get("/camyla-jobs/{job_id}", response_model=CamylaJobStatus)
def get_camyla_job(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return CamylaJobStatus(
        job_id=job["job_id"],
        status=job["status"],
        progress=job.get("progress", 0),
        dataset_id=(job.get("payload") or {}).get("dataset_id"),
        runner_status=job.get("runner_status") or ("camyla" if job.get("runner") == "camyla" else "unknown"),
        error=job.get("error"),
    )


@router.get("/camyla-jobs/{job_id}/result", response_model=CamylaResult)
def get_camyla_result(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    if job.get("status") != "completed" or not job.get("result"):
        raise HTTPException(409, f"job not ready: status={job.get('status')}")
    return CamylaResult(**job["result"])
