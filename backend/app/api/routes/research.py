import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings

from app.core.database import get_db
from app.core.research_auth import ResearchPrincipal, get_research_principal, require_research_role
from app.models.research_literature_job import ResearchLiteratureJob
from app.services import literature_adapter, research_experiment_service, research_png_benchmark, research_service

router = APIRouter(prefix="/api/research", tags=["research"])


class DatasetCreate(BaseModel):
    name: str
    description: str | None = None
    source: str = "platform_clinical"
    filter_criteria: dict | None = None


class AddMembersBody(BaseModel):
    study_instance_uids: list[str] = Field(min_length=1)


class ExperimentCreate(BaseModel):
    dataset_id: int | None = None
    experiment_type: str = "feature_extraction"
    name: str
    input_params: dict | None = None


class LiteratureQuery(BaseModel):
    job_type: str = "search"
    query_text: str
    max_results: int = Field(default=20, ge=1, le=50)


class LiteratureSearchBody(BaseModel):
    query: str = Field(min_length=1)
    max_results: int = Field(default=20, ge=1, le=50)


class PaperJobCreateBody(BaseModel):
    dataset_id: int
    research_topic: str | None = None
    runner_type: str = "outline"


class ImportPngBenchmarkBody(BaseModel):
    manifest_path: str = "data/benchmarks/pancreas_png_mini/manifest.json"
    dataset_name: str | None = None
    reuse_code: str | None = None


class PngSegEvalBody(BaseModel):
    prediction_dir: str = Field(min_length=1)


class LiteratureQaBody(BaseModel):
    question: str = Field(min_length=1)
    max_sources: int = Field(default=5, ge=1, le=20)


class CamylaJobCreateBody(BaseModel):
    dataset_id: int
    research_topic: str | None = None
    literature_query: str | None = None
    include_literature: bool = True
    camyla_mode: str = "debug_baseline"


class ResearchAnnotationLaunchBody(BaseModel):
    study_instance_uid: str | None = None


class ResearchAnnotationImportBody(BaseModel):
    payload: dict | None = None


@router.get("/me")
def research_me(p: ResearchPrincipal = Depends(get_research_principal)):
    return {"username": p.username, "role": p.role, "user_id": p.user_id}


@router.get("/cases/search")
def search_cases(
    modality: str | None = None,
    hasAi: bool | None = None,
    hasAnnotation: bool | None = None,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return research_service.search_cases(db, modality, hasAi, hasAnnotation)


@router.get("/studies/{study_uid}/artifacts")
def study_artifacts(
    study_uid: str,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return research_service.study_research_view(db, study_uid)


@router.get("/datasets")
def list_datasets(
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    rows = research_service.list_datasets(db)
    out = []
    for d in rows:
        stats = research_service.dataset_stats(db, d.id)
        out.append(
            {
                "id": d.id,
                "code": d.code,
                "name": d.name,
                "description": d.description,
                "version_number": d.version_number,
                "status": d.status,
                "source": d.source,
                "anonymization_policy": d.anonymization_policy,
                "sample_count": stats["sample_count"],
                "created_at": d.created_at,
            }
        )
    return out


@router.post("/datasets")
def create_dataset(
    body: DatasetCreate,
    db: Session = Depends(get_db),
    p: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    d = research_service.create_dataset(
        db, p, body.name, body.description, body.source, body.filter_criteria
    )
    return {"id": d.id, "code": d.code, "name": d.name, "version_number": d.version_number}


@router.post("/datasets/import-png-benchmark")
def import_png_benchmark(
    body: ImportPngBenchmarkBody,
    db: Session = Depends(get_db),
    p: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    root = Path(__file__).resolve().parents[4]
    manifest = root / body.manifest_path.replace("\\", "/")
    if not manifest.is_file():
        raise HTTPException(404, f"manifest not found: {body.manifest_path}")
    try:
        ds, added = research_png_benchmark.register_png_benchmark_from_manifest(
            db,
            p,
            manifest,
            dataset_name=body.dataset_name,
            reuse_code=body.reuse_code,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    stats = research_service.dataset_stats(db, ds.id)
    return {
        "id": ds.id,
        "code": ds.code,
        "name": ds.name,
        "version_number": ds.version_number,
        "added": added,
        "sample_count": stats["sample_count"],
        "task_type": "segmentation",
        "source": ds.source,
    }


@router.post("/datasets/{dataset_id}/segmentation-eval")
def png_segmentation_eval(
    dataset_id: int,
    body: PngSegEvalBody,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    from app.services.research_png_seg_eval import evaluate_png_segmentation_dataset

    if not research_service.get_dataset(db, dataset_id):
        raise HTTPException(404, "dataset not found")
    try:
        return evaluate_png_segmentation_dataset(db, dataset_id, body.prediction_dir)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/datasets/{dataset_id}")
def get_dataset(
    dataset_id: int,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    d = research_service.get_dataset(db, dataset_id)
    if not d:
        raise HTTPException(404, "dataset not found")
    stats = research_service.dataset_stats(db, dataset_id)
    return {
        "id": d.id,
        "code": d.code,
        "name": d.name,
        "description": d.description,
        "version_number": d.version_number,
        "status": d.status,
        "source": d.source,
        "anonymization_policy": d.anonymization_policy,
        "filter_criteria": json.loads(d.filter_criteria_json or "{}"),
        "sample_count": stats["sample_count"],
    }


@router.get("/datasets/{dataset_id}/members")
def list_members(
    dataset_id: int,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    if not research_service.get_dataset(db, dataset_id):
        raise HTTPException(404, "dataset not found")
    return research_service.list_members(db, dataset_id)


@router.post("/datasets/{dataset_id}/members")
def add_members(
    dataset_id: int,
    body: AddMembersBody,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    try:
        n = research_service.add_members(db, dataset_id, body.study_instance_uids)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return {"added": n, "sample_count": research_service.dataset_stats(db, dataset_id)["sample_count"]}


@router.get("/experiments")
def list_experiments(
    datasetId: int | None = Query(None),
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    rows = research_experiment_service.list_experiments(db, datasetId)
    return [
        {
            "id": e.id,
            "dataset_id": e.dataset_id,
            "experiment_type": e.experiment_type,
            "name": e.name,
            "status": e.status,
            "progress": e.progress,
            "created_at": e.created_at,
        }
        for e in rows
    ]


@router.post("/experiments")
def create_experiment(
    body: ExperimentCreate,
    db: Session = Depends(get_db),
    p: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    e = research_experiment_service.create_experiment(
        db, p, body.dataset_id, body.experiment_type, body.name, body.input_params
    )
    return {"id": e.id, "status": e.status}


@router.get("/experiments/{exp_id}")
def get_experiment(
    exp_id: int,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    e = research_experiment_service.get_experiment(db, exp_id)
    if not e:
        raise HTTPException(404, "experiment not found")
    return {
        "id": e.id,
        "dataset_id": e.dataset_id,
        "experiment_type": e.experiment_type,
        "name": e.name,
        "status": e.status,
        "progress": e.progress,
        "result": json.loads(e.result_json) if e.result_json else None,
        "error_message": e.error_message,
    }


@router.get("/experiments/{exp_id}/features/export")
def export_experiment_features(
    exp_id: int,
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    e = research_experiment_service.get_experiment(db, exp_id)
    if not e:
        raise HTTPException(404, "experiment not found")
    if e.status != "completed" or not e.result_json:
        raise HTTPException(409, "experiment result not ready")
    result = json.loads(e.result_json)
    content, media_type, filename = research_experiment_service.export_features(result, format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/experiments/{exp_id}/ml/export")
def export_experiment_ml(
    exp_id: int,
    format: str = Query("json", pattern="^(json|csv|txt)$"),
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    e = research_experiment_service.get_experiment(db, exp_id)
    if not e:
        raise HTTPException(404, "experiment not found")
    if e.status != "completed" or not e.result_json:
        raise HTTPException(409, "experiment result not ready")
    result = json.loads(e.result_json)
    if result.get("schema") != "medimg.research.ml.v1":
        raise HTTPException(400, "not an ml_modeling experiment")
    content, media_type, filename = research_experiment_service.export_ml_result(result, format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/literature/jobs")
def create_literature_job(
    body: LiteratureQuery,
    db: Session = Depends(get_db),
    p: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    result = literature_adapter.search_literature(body.query_text, body.job_type, body.max_results)
    job = ResearchLiteratureJob(
        job_type=body.job_type,
        query_text=body.query_text,
        status="completed",
        result_json=json.dumps(result, ensure_ascii=False),
        created_by_user_id=p.user_id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"id": job.id, "status": job.status, "result": result}


@router.post("/literature/search")
def literature_search(
    body: LiteratureSearchBody,
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return literature_adapter.search_literature(body.query, max_results=body.max_results)


@router.post("/literature/qa")
def literature_qa(
    body: LiteratureQaBody,
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return literature_adapter.literature_qa(body.question, body.max_sources)


@router.post("/literature/index-local")
async def literature_index_local(
    file: UploadFile = File(...),
    title: str | None = Form(None),
    doi: str | None = Form(None),
    pmid: str | None = Form(None),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    content = await file.read()
    if not content:
        raise HTTPException(400, "empty file")
    settings = get_settings()
    settings.paper_library_root.mkdir(parents=True, exist_ok=True)
    return literature_adapter.index_local_paper(
        upload_bytes=content,
        filename=file.filename or "upload.pdf",
        title=title,
        doi=doi,
        pmid=pmid,
    )


@router.get("/literature/documents")
def literature_documents(
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return literature_adapter.list_indexed_documents()


@router.post("/papers/jobs")
def create_paper_job(
    body: PaperJobCreateBody,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    d = research_service.get_dataset(db, body.dataset_id)
    if not d:
        raise HTTPException(404, "dataset not found")
    stats = research_service.dataset_stats(db, body.dataset_id)
    topic = body.research_topic or d.name
    return literature_adapter.create_paper_job(
        dataset_id=body.dataset_id,
        dataset_code=d.code,
        dataset_name=d.name,
        sample_count=stats["sample_count"],
        research_topic=topic,
        runner_type=body.runner_type,
    )


@router.get("/papers/jobs/{job_id}")
def get_paper_job(
    job_id: str,
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return literature_adapter.get_paper_job(job_id)


@router.get("/papers/jobs/{job_id}/result")
def get_paper_job_result(
    job_id: str,
    _: ResearchPrincipal = Depends(get_research_principal),
):
    return literature_adapter.get_paper_result(job_id)


@router.post("/papers/generate")
def generate_paper_stub(
    datasetId: int = Query(...),
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    d = research_service.get_dataset(db, datasetId)
    if not d:
        raise HTTPException(404, "dataset not found")
    stats = research_service.dataset_stats(db, datasetId)
    return literature_adapter.generate_paper_outline(d.code, stats["sample_count"])


@router.post("/auto-research/jobs")
def create_auto_research_job_route(
    body: CamylaJobCreateBody,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    from app.services import camyla_adapter

    d = research_service.get_dataset(db, body.dataset_id)
    if not d:
        raise HTTPException(404, "dataset not found")
    return camyla_adapter.create_auto_research_job(
        db,
        body.dataset_id,
        body.research_topic or d.name,
        literature_query=body.literature_query,
        include_literature=body.include_literature,
        camyla_mode=body.camyla_mode,
    )


@router.get("/auto-research/jobs/{job_id}")
def get_auto_research_job_route(job_id: str, _: ResearchPrincipal = Depends(get_research_principal)):
    from app.services import camyla_adapter

    return camyla_adapter.get_camyla_job(job_id)


@router.get("/auto-research/jobs/{job_id}/result")
def get_auto_research_result_route(job_id: str, _: ResearchPrincipal = Depends(get_research_principal)):
    from app.services import camyla_adapter

    return camyla_adapter.get_camyla_result(job_id)


@router.get("/camyla/preflight")
def camyla_preflight_route(_: ResearchPrincipal = Depends(get_research_principal)):
    from app.services.camyla_preflight import camyla_preflight

    return camyla_preflight()


@router.get("/auto-research/jobs/{job_id}/assets")
def get_auto_research_assets(job_id: str, _: ResearchPrincipal = Depends(get_research_principal)):
    from app.services import camyla_adapter

    return camyla_adapter.get_job_assets(job_id)


@router.post("/datasets/{dataset_id}/annotation/jobs")
def launch_research_annotation(
    dataset_id: int,
    body: ResearchAnnotationLaunchBody,
    db: Session = Depends(get_db),
    p: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    from app.services import research_annotation_service

    try:
        return research_annotation_service.launch_dataset_annotation(
            db,
            dataset_id,
            study_instance_uid=body.study_instance_uid,
            created_by_user_id=p.user_id,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/datasets/{dataset_id}/annotation/jobs")
def list_research_annotation_jobs(
    dataset_id: int,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    from app.services import research_annotation_service

    return research_annotation_service.list_dataset_annotation_sessions(db, dataset_id)


@router.get("/annotation/jobs/{session_id}")
def get_research_annotation_job(
    session_id: int,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(get_research_principal),
):
    from app.services import research_annotation_service

    try:
        return research_annotation_service.get_session(db, session_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/annotation/jobs/{session_id}/import")
def import_research_annotation(
    session_id: int,
    body: ResearchAnnotationImportBody,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    from app.services import research_annotation_service

    try:
        return research_annotation_service.import_session_to_provenance(db, session_id, body.payload)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/annotation/assets/datasets/{dataset_id}/samples/{study_uid}/image")
def serve_research_annotation_image(
    dataset_id: int,
    study_uid: str,
    db: Session = Depends(get_db),
):
    from app.services import research_annotation_service

    try:
        path = research_annotation_service.resolve_image_path(db, dataset_id, study_uid)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FileResponse(path, media_type="image/png")


@router.post("/camyla/jobs")
def create_camyla_job(
    body: CamylaJobCreateBody,
    db: Session = Depends(get_db),
    _: ResearchPrincipal = Depends(require_research_role("researcher")),
):
    from app.services import camyla_adapter

    d = research_service.get_dataset(db, body.dataset_id)
    if not d:
        raise HTTPException(404, "dataset not found")
    return camyla_adapter.create_camyla_job(db, body.dataset_id, body.research_topic or d.name)


@router.get("/camyla/jobs/{job_id}")
def get_camyla_job(
    job_id: str,
    _: ResearchPrincipal = Depends(get_research_principal),
):
    from app.services import camyla_adapter

    return camyla_adapter.get_camyla_job(job_id)


@router.get("/camyla/jobs/{job_id}/result")
def get_camyla_job_result(
    job_id: str,
    _: ResearchPrincipal = Depends(get_research_principal),
):
    from app.services import camyla_adapter

    return camyla_adapter.get_camyla_result(job_id)