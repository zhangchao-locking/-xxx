"""Literature search and paper generation adapters (external services or stub)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings

LITERATURE_SCHEMA_V2 = "medimg.research.literature.v2"


def _literature_enabled() -> bool:
    settings = get_settings()
    return bool(settings.paper_search_enabled)


def _literature_base() -> str | None:
    settings = get_settings()
    url = (settings.literature_service_url or "").strip()
    return url.rstrip("/") if url else None


def _paper_agent_base() -> str | None:
    settings = get_settings()
    url = (settings.paper_generation_service_url or "").strip()
    return url.rstrip("/") if url else None


def _stub_search(query_text: str) -> dict[str, Any]:
    return {
        "schema": LITERATURE_SCHEMA_V2,
        "query": query_text,
        "hits": [],
        "note": "Configure LITERATURE_SERVICE_URL for live search",
        "source": "stub",
    }


def search_literature(query_text: str, job_type: str = "search", max_results: int = 20) -> dict[str, Any]:
    if not _literature_enabled():
        out = _stub_search(query_text)
        out["note"] = "Paper search disabled (PAPER_SEARCH_ENABLED=false)"
        return out

    base = _literature_base()
    if base:
        url = base + "/v1/search"
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    url,
                    json={"query": query_text, "job_type": job_type, "max_results": max_results},
                )
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            out = _stub_search(query_text)
            out["error"] = str(exc)[:500]
            out["source"] = "adapter_error"
            return out
    return _stub_search(query_text)


def literature_qa(question: str, max_sources: int = 5) -> dict[str, Any]:
    if not _literature_enabled():
        return {
            "schema": "medimg.research.literature.qa.v1",
            "question": question,
            "answer": "Literature Q&A disabled (PAPER_SEARCH_ENABLED=false)",
            "sources": [],
            "source_count": 0,
            "source": "stub",
        }

    base = _literature_base()
    if base:
        url = base + "/v1/qa"
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(url, json={"question": question, "max_sources": max_sources})
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            return {
                "schema": "medimg.research.literature.qa.v1",
                "question": question,
                "answer": f"Q&A service error: {str(exc)[:300]}",
                "sources": [],
                "source_count": 0,
                "source": "adapter_error",
            }
    return {
        "schema": "medimg.research.literature.qa.v1",
        "question": question,
        "answer": "Configure LITERATURE_SERVICE_URL for citation-backed Q&A.",
        "sources": [],
        "source_count": 0,
        "source": "stub",
    }


def index_local_paper(
    file_path: Path | None = None,
    *,
    upload_bytes: bytes | None = None,
    filename: str | None = None,
    title: str | None = None,
    doi: str | None = None,
    pmid: str | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    settings.paper_library_root.mkdir(parents=True, exist_ok=True)

    base = _literature_base()
    if base:
        try:
            if upload_bytes is not None and filename:
                url = base + "/v1/index/local/upload"
                with httpx.Client(timeout=120.0) as client:
                    files = {"file": (filename, upload_bytes, "application/pdf")}
                    data = {k: v for k, v in {"title": title, "doi": doi, "pmid": pmid}.items() if v}
                    resp = client.post(url, files=files, data=data)
                    resp.raise_for_status()
                    return resp.json()
            if file_path and file_path.exists():
                url = base + "/v1/index/local"
                with httpx.Client(timeout=120.0) as client:
                    resp = client.post(
                        url,
                        json={
                            "file_path": str(file_path.resolve()),
                            "title": title,
                            "doi": doi,
                            "pmid": pmid,
                        },
                    )
                    resp.raise_for_status()
                    return resp.json()
        except Exception as exc:
            return {
                "schema": "medimg.research.literature.index.v1",
                "error": str(exc)[:500],
                "source": "adapter_error",
            }

    # Stub: save file locally without indexing service
    if upload_bytes is not None and filename:
        doc_id = uuid.uuid4().hex[:12]
        dest = settings.paper_library_root / f"{doc_id}_{filename}"
        dest.write_bytes(upload_bytes)
        return {
            "schema": "medimg.research.literature.index.v1",
            "document": {
                "document_id": doc_id,
                "title": title or filename,
                "file_name": dest.name,
                "indexed_at": datetime.now(timezone.utc).isoformat(),
                "note": "saved locally; configure LITERATURE_SERVICE_URL for full indexing",
            },
            "source": "stub",
        }
    return {
        "schema": "medimg.research.literature.index.v1",
        "error": "No file provided or LITERATURE_SERVICE_URL not configured",
        "source": "stub",
    }


def list_indexed_documents() -> dict[str, Any]:
    base = _literature_base()
    if base:
        url = base + "/v1/documents"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            return {
                "schema": "medimg.research.literature.documents.v1",
                "documents": [],
                "total": 0,
                "error": str(exc)[:500],
                "source": "adapter_error",
            }

    # Stub: list files in paper library dir
    settings = get_settings()
    docs = []
    if settings.paper_library_root.exists():
        for f in sorted(settings.paper_library_root.glob("*")):
            if f.is_file():
                docs.append(
                    {
                        "document_id": f.stem.split("_")[0] if "_" in f.stem else f.stem,
                        "title": f.name,
                        "file_name": f.name,
                        "indexed_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
                        "char_count": 0,
                        "local_only": True,
                    }
                )
    return {
        "schema": "medimg.research.literature.documents.v1",
        "documents": docs,
        "total": len(docs),
        "source": "stub",
    }


def generate_paper_outline(dataset_code: str, sample_count: int) -> dict[str, Any]:
    """Legacy stub — prefer create_paper_job for async workflow."""
    settings = get_settings()
    if settings.paper_generation_service_url:
        url = settings.paper_generation_service_url.rstrip("/") + "/v1/outline"
        try:
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(url, json={"dataset_code": dataset_code, "sample_count": sample_count})
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            return {
                "schema": "medimg.research.paper.v1",
                "status": "error",
                "error": str(exc)[:500],
            }
    return {
        "schema": "medimg.research.paper.v1",
        "status": "draft_stub",
        "dataset_code": dataset_code,
        "sample_count": sample_count,
        "sections": ["abstract", "methods", "results", "discussion"],
        "source": "stub",
    }


def create_paper_job(
    *,
    dataset_id: int,
    dataset_code: str | None = None,
    dataset_name: str | None = None,
    sample_count: int = 0,
    research_topic: str | None = None,
    runner_type: str = "outline",
) -> dict[str, Any]:
    settings = get_settings()
    if not settings.paper_agent_enabled:
        return _stub_paper_job(dataset_id, dataset_code, dataset_name, sample_count, research_topic, note="disabled")

    base = _paper_agent_base()
    if base:
        url = base + "/v1/paper-jobs"
        payload = {
            "dataset_id": dataset_id,
            "dataset_code": dataset_code,
            "dataset_name": dataset_name,
            "sample_count": sample_count,
            "research_topic": research_topic,
            "literature_query": research_topic or dataset_name,
            "runner_type": runner_type,
        }
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            out = _stub_paper_job(dataset_id, dataset_code, dataset_name, sample_count, research_topic)
            out["error"] = str(exc)[:500]
            out["source"] = "adapter_error"
            return out
    return _stub_paper_job(dataset_id, dataset_code, dataset_name, sample_count, research_topic)


def _stub_paper_job(
    dataset_id: int,
    dataset_code: str | None,
    dataset_name: str | None,
    sample_count: int,
    research_topic: str | None,
    note: str | None = None,
) -> dict[str, Any]:
    job_id = f"stub-{uuid.uuid4().hex[:12]}"
    topic = research_topic or dataset_name or "medical imaging"
    return {
        "schema": "medimg.research.paper.job.v1",
        "job_id": job_id,
        "status": "completed",
        "progress": 100,
        "dataset_id": dataset_id,
        "runner": "stub",
        "note": note or "Configure PAPER_GENERATION_SERVICE_URL for async paper agent",
        "result_preview": {
            "outline": ["Abstract", "Methods", "Results", "Discussion"],
            "topic": topic,
            "dataset_code": dataset_code,
            "sample_count": sample_count,
        },
    }


def get_paper_job(job_id: str) -> dict[str, Any]:
    if job_id.startswith("stub-"):
        return {
            "schema": "medimg.research.paper.job.v1",
            "job_id": job_id,
            "status": "completed",
            "progress": 100,
            "runner": "stub",
        }
    base = _paper_agent_base()
    if base:
        url = base + f"/v1/paper-jobs/{job_id}"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return {"schema": "medimg.research.paper.job.v1", "job_id": job_id, "status": "failed", "error": "not found"}
            return {"schema": "medimg.research.paper.job.v1", "job_id": job_id, "status": "failed", "error": str(exc)[:500]}
        except Exception as exc:
            return {"schema": "medimg.research.paper.job.v1", "job_id": job_id, "status": "failed", "error": str(exc)[:500]}
    return {
        "schema": "medimg.research.paper.job.v1",
        "job_id": job_id,
        "status": "failed",
        "error": "PAPER_GENERATION_SERVICE_URL not configured",
        "source": "stub",
    }


def get_paper_result(job_id: str) -> dict[str, Any]:
    if job_id.startswith("stub-"):
        return {
            "schema": "medimg.research.paper.result.v1",
            "job_id": job_id,
            "status": "completed",
            "outline": ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion"],
            "sections": [
                {"key": "abstract", "title": "Abstract", "content": "Stub abstract — configure paper-agent-service for real drafts."},
                {"key": "methods", "title": "Methods", "content": "Stub methods section."},
            ],
            "references": [],
            "note": "stub result",
        }
    base = _paper_agent_base()
    if base:
        url = base + f"/v1/paper-jobs/{job_id}/result"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url)
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            return {
                "schema": "medimg.research.paper.result.v1",
                "job_id": job_id,
                "status": "failed",
                "error": str(exc)[:500],
            }
    return {
        "schema": "medimg.research.paper.result.v1",
        "job_id": job_id,
        "status": "failed",
        "error": "PAPER_GENERATION_SERVICE_URL not configured",
        "source": "stub",
    }
