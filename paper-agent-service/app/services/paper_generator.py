"""Stub paper generator — replace with Camyla runner later."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings
from app.schemas.paper import PaperResult, PaperSection

logger = logging.getLogger(__name__)


async def fetch_literature(query: str) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.literature_service_url:
        return []
    url = settings.literature_service_url.rstrip("/") + "/v1/search"
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json={"query": query, "max_results": 10})
            resp.raise_for_status()
            data = resp.json()
        return data.get("hits") or []
    except Exception as exc:
        logger.warning("Literature fetch failed: %s", exc)
        return []


def build_outline(topic: str, sample_count: int) -> list[str]:
    return [
        "Abstract",
        "Introduction",
        f"Materials and Methods ({sample_count} samples)",
        "Results",
        "Discussion",
        "Conclusion",
        "References",
    ]


def build_sections(topic: str, dataset_name: str, sample_count: int, refs: list[dict]) -> list[PaperSection]:
    ref_note = f"{len(refs)} references retrieved" if refs else "no references retrieved"
    return [
        PaperSection(
            key="abstract",
            title="Abstract",
            content=(
                f"This draft summarizes research on {topic} using dataset '{dataset_name}' "
                f"with {sample_count} imaging samples. {ref_note}. "
                "Replace this stub with Camyla-generated content."
            ),
        ),
        PaperSection(
            key="methods",
            title="Methods",
            content=(
                f"Dataset: {dataset_name}. Sample count: {sample_count}. "
                "Imaging preprocessing, feature extraction, and evaluation protocols "
                "should be documented here once the experiment pipeline is connected."
            ),
        ),
        PaperSection(
            key="results",
            title="Results",
            content="Preliminary results placeholder. Connect experiment outputs from the research platform.",
        ),
        PaperSection(
            key="discussion",
            title="Discussion",
            content=(
                f"Discussion draft for {topic}. Literature context includes {ref_note}. "
                "Integrate Camyla runner for automated synthesis."
            ),
        ),
    ]


async def run_stub_job(job: dict[str, Any], update_cb) -> PaperResult:
    payload = job.get("payload") or {}
    topic = payload.get("research_topic") or payload.get("dataset_name") or "medical imaging research"
    dataset_name = payload.get("dataset_name") or f"dataset-{payload.get('dataset_id')}"
    sample_count = int(payload.get("sample_count") or 0)
    lit_query = payload.get("literature_query") or topic

    await update_cb(status="running", progress=10)
    refs = await fetch_literature(lit_query)
    await update_cb(status="running", progress=40)

    outline = build_outline(topic, sample_count)
    await update_cb(status="running", progress=70)

    sections = build_sections(topic, dataset_name, sample_count, refs)
    await update_cb(status="running", progress=90)

    result = PaperResult(
        job_id=job["job_id"],
        status="completed",
        outline=outline,
        sections=sections,
        references=refs[:10],
        note="stub runner — replace with Camyla via app/runners/camyla_runner.py",
    )
    await update_cb(status="completed", progress=100, result=result.model_dump(by_alias=True))
    return result
