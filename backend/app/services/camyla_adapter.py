"""Upgrade Camyla adapter — auto-research job creation with export + literature."""

from __future__ import annotations

import uuid
from typing import Any

import httpx

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.camyla_export_service import export_camyla_input
from app.services.dataset_export_service import export_dataset_manifest
from app.services import literature_adapter
from app.services.camyla_job_assets import load_job_assets, persist_job_assets


def _paper_agent_base() -> str | None:
    url = (get_settings().paper_generation_service_url or "").strip()
    return url.rstrip("/") if url else None


def create_auto_research_job(
    db: Session,
    dataset_id: int,
    research_topic: str,
    *,
    literature_query: str | None = None,
    include_literature: bool = True,
    camyla_mode: str = "debug_baseline",
) -> dict[str, Any]:
    platform_job_id = uuid.uuid4().hex[:16]
    export_meta = export_camyla_input(db, dataset_id, platform_job_id)
    manifest = export_dataset_manifest(db, dataset_id)
    manifest["research_topic"] = research_topic
    manifest["task_type"] = "auto_research"
    manifest["platform_job_id"] = platform_job_id
    manifest["camyla_input"] = export_meta
    manifest["camyla_mode"] = camyla_mode
    if camyla_mode == "with_literature":
        include_literature = True
    if camyla_mode == "baseline_only":
        include_literature = False
    if export_meta.get("export_manifest", {}).get("platform_context"):
        ctx = export_meta["export_manifest"]["platform_context"]
        manifest["segmentation_eval_summary"] = ctx.get("segmentation_eval_summary")
        manifest["experiment_summaries"] = [ctx] if ctx else []

    literature_ctx: dict[str, Any] = {"query": literature_query or research_topic, "references": []}
    if include_literature and (literature_query or research_topic):
        search = literature_adapter.search_literature(
            literature_query or research_topic,
            max_results=10,
        )
        literature_ctx = {
            "query": search.get("query") or literature_query,
            "hits": search.get("hits") or [],
            "references": [
                {
                    "title": h.get("title"),
                    "authors": h.get("authors"),
                    "year": h.get("year"),
                    "source": h.get("source"),
                    "doi": h.get("doi"),
                    "abstract": (h.get("abstract") or "")[:400],
                }
                for h in (search.get("hits") or [])[:10]
            ],
            "source": search.get("source"),
            "related_work_summary": _summarize_literature(search.get("hits") or []),
        }
        manifest["literature_refs"] = literature_ctx["references"]
        manifest["literature_context"] = literature_ctx

    payload = {
        "task_type": "auto_research",
        "runner_type": "camyla",
        "dataset_id": dataset_id,
        "research_topic": research_topic,
        "literature_query": literature_query,
        "manifest": manifest,
        "platform_job_id": platform_job_id,
        "camyla_mode": camyla_mode,
    }

    base = _paper_agent_base()
    if base:
        url = base + "/v1/auto-research-jobs"
        try:
            with httpx.Client(timeout=90.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                out = resp.json()
                out["platform_job_id"] = platform_job_id
                out["exported_sample_count"] = export_meta.get("exported_sample_count")
                return out
        except Exception as exc:
            return _stub_response(dataset_id, manifest, platform_job_id, export_meta, str(exc)[:500])

    # Fallback: legacy camyla-jobs endpoint shape
    if base:
        try:
            with httpx.Client(timeout=90.0) as client:
                resp = client.post(
                    base + "/v1/camyla-jobs",
                    json={
                        "dataset_id": dataset_id,
                        "research_topic": research_topic,
                        "manifest": manifest,
                        "task_type": "auto_research",
                    },
                )
                resp.raise_for_status()
                out = resp.json()
                out["platform_job_id"] = platform_job_id
                return out
        except Exception:
            pass

    return _stub_response(dataset_id, manifest, platform_job_id, export_meta, "PAPER_GENERATION_SERVICE_URL not configured")


def create_camyla_job(db: Session, dataset_id: int, research_topic: str) -> dict[str, Any]:
    return create_auto_research_job(db, dataset_id, research_topic, include_literature=True)


def _summarize_literature(hits: list[dict]) -> str:
    if not hits:
        return "No literature hits prefetched."
    lines = []
    for i, h in enumerate(hits[:5], 1):
        title = h.get("title") or "Untitled"
        year = h.get("year") or "—"
        lines.append(f"{i}. {title} ({year})")
    return "Related work prefetch:\n" + "\n".join(lines)


def _stub_response(
    dataset_id: int,
    manifest: dict,
    platform_job_id: str,
    export_meta: dict,
    error: str | None,
) -> dict[str, Any]:
    return {
        "schema": "medimg.research.camyla.job.v1",
        "job_id": f"camyla-stub-{platform_job_id[:8]}",
        "status": "failed",
        "progress": 0,
        "dataset_id": dataset_id,
        "runner_status": "paper_agent_unreachable",
        "platform_job_id": platform_job_id,
        "exported_sample_count": export_meta.get("exported_sample_count"),
        "error": error or "paper-agent unreachable",
        "note": "Configure PAPER_GENERATION_SERVICE_URL and restart paper-agent-service",
    }


def get_camyla_job(job_id: str) -> dict[str, Any]:
    if job_id.startswith("camyla-stub-"):
        return {
            "schema": "medimg.research.camyla.job.v1",
            "job_id": job_id,
            "status": "failed",
            "progress": 0,
            "runner_status": "paper_agent_unreachable",
        }
    base = _paper_agent_base()
    if base:
        for path in (f"/v1/auto-research-jobs/{job_id}", f"/v1/camyla-jobs/{job_id}"):
            try:
                with httpx.Client(timeout=30.0) as client:
                    resp = client.get(base + path)
                    resp.raise_for_status()
                    return resp.json()
            except Exception:
                continue
        return {"schema": "medimg.research.camyla.job.v1", "job_id": job_id, "status": "failed", "error": "paper-agent unreachable"}
    return {"schema": "medimg.research.camyla.job.v1", "job_id": job_id, "status": "failed", "error": "not configured"}


def get_camyla_result(job_id: str) -> dict[str, Any]:
    if job_id.startswith("camyla-stub-"):
        return {
            "schema": "medimg.research.camyla.result.v2",
            "job_id": job_id,
            "runner_status": "paper_agent_unreachable",
            "errors": [{"code": "paper_agent_unreachable", "message": "stub job"}],
        }
    base = _paper_agent_base()
    result: dict[str, Any] | None = None
    platform_job_id: str | None = None
    status = "unknown"
    if base:
        for path in (f"/v1/auto-research-jobs/{job_id}/result", f"/v1/camyla-jobs/{job_id}/result"):
            try:
                with httpx.Client(timeout=30.0) as client:
                    resp = client.get(base + path)
                    if resp.status_code == 409:
                        job_resp = client.get(base + f"/v1/auto-research-jobs/{job_id}")
                        if job_resp.status_code == 200:
                            job = job_resp.json()
                            platform_job_id = job.get("platform_job_id")
                            status = job.get("status") or "failed"
                            if job.get("error"):
                                result = {
                                    "schema": "medimg.research.camyla.result.v2",
                                    "job_id": job_id,
                                    "runner_status": job.get("runner_status") or "failed",
                                    "errors": [{"code": job.get("runner_status"), "message": job.get("error")}],
                                }
                                if platform_job_id:
                                    persist_job_assets(
                                        platform_job_id,
                                        job_id=job_id,
                                        status=status,
                                        runner_status=result.get("runner_status", "failed"),
                                        result=result,
                                        error=job.get("error"),
                                    )
                                return result
                    resp.raise_for_status()
                    result = resp.json()
                    break
            except Exception:
                continue
    if result is None:
        return {"schema": "medimg.research.camyla.result.v2", "job_id": job_id, "runner_status": "failed", "errors": [{"code": "not_configured", "message": "paper-agent unreachable"}]}

    platform_job_id = result.get("platform_job_id") or (result.get("plan") or {}).get("platform_job_id")
    if not platform_job_id:
        try:
            with httpx.Client(timeout=15.0) as client:
                job_resp = client.get(base + f"/v1/auto-research-jobs/{job_id}")
                if job_resp.status_code == 200:
                    platform_job_id = job_resp.json().get("platform_job_id")
                    status = job_resp.json().get("status") or "completed"
        except Exception:
            status = "completed"

    if platform_job_id and result.get("runner_status") in ("camyla_completed", "camyla_invoked"):
        assets = persist_job_assets(
            platform_job_id,
            job_id=job_id,
            status=status,
            runner_status=result.get("runner_status", "unknown"),
            result=result,
        )
        result["asset_paths"] = assets
    elif platform_job_id and result.get("errors"):
        persist_job_assets(
            platform_job_id,
            job_id=job_id,
            status="failed",
            runner_status=result.get("runner_status", "failed"),
            result=result,
            error=str(result.get("errors")),
        )
    return result


def get_job_assets(job_id: str) -> dict[str, Any]:
    base = _paper_agent_base()
    platform_job_id: str | None = None
    if base:
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(base + f"/v1/auto-research-jobs/{job_id}")
                if resp.status_code == 200:
                    platform_job_id = resp.json().get("platform_job_id")
        except Exception:
            pass
    if not platform_job_id:
        return {"schema": "medimg.camyla.assets.v1", "job_id": job_id, "found": False}
    assets = load_job_assets(platform_job_id)
    if not assets:
        result = get_camyla_result(job_id)
        assets = load_job_assets(platform_job_id)
        if assets:
            assets["refreshed_from_result"] = True
        else:
            return {
                "schema": "medimg.camyla.assets.v1",
                "job_id": job_id,
                "platform_job_id": platform_job_id,
                "found": False,
                "runner_status": result.get("runner_status"),
            }
    return {
        "schema": "medimg.camyla.assets.v1",
        "job_id": job_id,
        "platform_job_id": platform_job_id,
        "found": True,
        "output_dir": f"data/camyla_jobs/{platform_job_id}/output",
        **assets,
    }
