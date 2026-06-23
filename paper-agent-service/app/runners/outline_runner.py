"""Outline runner — structured outline from experiment metrics + literature hits."""

from __future__ import annotations

from typing import Any

from app.schemas.paper import PaperResult, PaperSection
from app.services.paper_generator import build_outline, build_sections, fetch_literature


async def run_outline_job(job: dict[str, Any], update_cb) -> PaperResult:
    payload = job.get("payload") or {}
    topic = payload.get("research_topic") or payload.get("dataset_name") or "medical imaging research"
    dataset_name = payload.get("dataset_name") or f"dataset-{payload.get('dataset_id')}"
    sample_count = int(payload.get("sample_count") or 0)
    lit_query = payload.get("literature_query") or topic

    await update_cb(status="running", progress=10)
    refs = await fetch_literature(lit_query)
    await update_cb(status="running", progress=50)

    outline = build_outline(topic, sample_count)
    sections = build_sections(topic, dataset_name, sample_count, refs)
    sections.insert(
        1,
        PaperSection(
            key="outline_detail",
            title="Structured Outline",
            content=(
                f"Research topic: {topic}. Literature hits: {len(refs)}. "
                f"Suggested sections: {', '.join(outline)}."
            ),
        ),
    )

    result = PaperResult(
        job_id=job["job_id"],
        status="completed",
        outline=outline,
        sections=sections,
        references=refs[:10],
        note="outline runner — metrics + literature synthesis",
    )
    await update_cb(status="completed", progress=100, result=result.model_dump(by_alias=True))
    return result
