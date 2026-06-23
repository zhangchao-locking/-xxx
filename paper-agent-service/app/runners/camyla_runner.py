"""Camyla auto-research runner — primary research execution engine."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.config import get_settings
from app.schemas.auto_research import AutoResearchResult
from app.services.camyla_bridge import CamylaBridgeError, build_platform_idea, camyla_root, run_camyla_pipeline
from app.services.literature_bridge import prefetch_literature

logger = logging.getLogger(__name__)


def _build_structured_result(
    job_id: str,
    manifest: dict,
    topic: str,
    idea_preview: dict,
    invoke_meta: dict | None,
    literature_ctx: dict,
    work_dir: Path,
    error: CamylaBridgeError | None = None,
) -> AutoResearchResult:
    refs = literature_ctx.get("references") or manifest.get("literature_refs") or []
    related = literature_ctx.get("related_work_summary") or manifest.get("literature_context", {}).get(
        "related_work_summary", ""
    )
    camyla_input = manifest.get("camyla_input") or {}
    ds = idea_preview.get("dataset") or {}
    hypothesis = ds.get("description") or topic
    plan = {
        "research_topic": topic,
        "dataset_code": manifest.get("dataset_code"),
        "dataset_name": manifest.get("dataset_name"),
        "sample_count": manifest.get("sample_count"),
        "task_type": manifest.get("task_type", "auto_research"),
        "hypothesis": hypothesis,
        "title": ds.get("full_name") or manifest.get("dataset_name"),
        "camyla_dataset_id": ds.get("dataset_id"),
        "exported_samples": camyla_input.get("exported_sample_count"),
        "input_dir": camyla_input.get("input_dir"),
        "experiment_summaries": manifest.get("experiment_summaries") or [],
        "segmentation_eval_summary": manifest.get("segmentation_eval_summary"),
    }
    stages = [
        {"stage": "export_input", "status": "completed", "detail": camyla_input.get("input_dir")},
        {
            "stage": "literature_prefetch",
            "status": "completed" if refs else "skipped",
            "detail": f"{len(refs)} references",
        },
    ]
    run_summary: dict[str, Any] = {"runner": "camyla", "work_dir": str(work_dir)}
    artifacts: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    logs_tail = ""

    if invoke_meta:
        completed = invoke_meta.get("runner_status") == "camyla_completed"
        stages.append(
            {
                "stage": "camyla_launch",
                "status": "completed" if completed else "failed",
                "detail": invoke_meta.get("runner_status") or f"exit={invoke_meta.get('return_code')}",
            }
        )
        run_summary.update(
            {
                "camyla_return_code": invoke_meta.get("return_code"),
                "started_at": invoke_meta.get("started_at"),
                "finished_at": invoke_meta.get("finished_at"),
                "idea_path": invoke_meta.get("idea_path"),
                "experiment_dir": invoke_meta.get("experiment_dir"),
            }
        )
        logs_tail = (invoke_meta.get("stdout_tail") or invoke_meta.get("stderr_tail") or "")[-4000:]
        for art in invoke_meta.get("artifacts") or []:
            artifacts.append(art)
        if not any(a.get("type") == "idea_json" for a in artifacts):
            artifacts.append({"type": "idea_json", "path": invoke_meta.get("idea_path")})
        if camyla_input.get("input_manifest_path"):
            artifacts.append({"type": "input_manifest", "path": camyla_input.get("input_manifest_path")})
    if error:
        errors.append({"code": error.code, "message": str(error), "detail": error.detail})
        stages.append({"stage": "camyla_launch", "status": "failed", "detail": error.code})

    paper_draft = {
        "outline": [
            "Abstract",
            "Introduction",
            "Related Work",
            "Methods",
            "Experiments",
            "Results",
            "Discussion",
            "Conclusion",
        ],
        "sections": [],
        "status": "camyla_completed" if invoke_meta and invoke_meta.get("runner_status") == "camyla_completed" else "outline_only",
    }
    if related:
        paper_draft["sections"].append({"key": "related_work", "title": "Related Work", "content": related})
    if invoke_meta and invoke_meta.get("experiment_dir"):
        paper_draft["sections"].append(
            {
                "key": "methods",
                "title": "Methods",
                "content": f"Camyla experiment completed. Artifacts: {invoke_meta.get('experiment_dir')}",
            }
        )

    runner_status = "camyla_completed"
    if error:
        runner_status = error.code
    elif invoke_meta:
        runner_status = invoke_meta.get("runner_status") or "camyla_subprocess_failed"

    return AutoResearchResult(
        job_id=job_id,
        runner_status=runner_status,
        task_type="auto_research",
        plan=plan,
        run_summary=run_summary,
        artifacts=artifacts,
        paper_draft=paper_draft,
        references=refs,
        related_work_summary=related,
        errors=errors,
        logs_tail=logs_tail,
        proposal_summary=hypothesis,
        baseline_plan=hypothesis,
        experiment_stages=stages,
        manuscript_outline=paper_draft.get("outline", []),
        note="Auto-research via Camyla platform launcher (pre-seeded baselines + debug-baseline mode).",
    )


async def run_camyla_job(
    job: dict[str, Any],
    update_cb: Callable[..., Awaitable[None]],
) -> AutoResearchResult:
    payload = job.get("payload") or {}
    manifest = payload.get("manifest") or {}
    topic = payload.get("research_topic") or manifest.get("research_topic") or manifest.get("dataset_name") or "medical imaging"
    job_id = job["job_id"]
    literature_query = payload.get("literature_query") or topic

    await update_cb(status="preparing", progress=5, runner_status="preflight")

    root = camyla_root()
    platform_launch = root / "platform" / "launch_platform.py"
    if not platform_launch.is_file() and not (root / "launch_camyla.py").is_file():
        err = CamylaBridgeError(
            "camyla_not_installed",
            f"Camyla not installed under {root}. See external/camyla/README.platform.md",
        )
        result = _build_structured_result(job_id, manifest, topic, {}, None, {}, Path(get_settings().job_store_root), err)
        await update_cb(status="failed", progress=100, error=f"[{err.code}] {err}", runner_status=err.code, result=result.model_dump(by_alias=True))
        raise err

    await update_cb(status="preparing", progress=15, runner_status="literature_prefetch")
    literature_ctx = manifest.get("literature_context") or prefetch_literature(literature_query)

    await update_cb(status="preparing", progress=25, runner_status="building_idea")
    idea_preview = build_platform_idea(manifest, topic)

    work_dir = Path(get_settings().job_store_root) / "camyla_runs" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)

    await update_cb(status="running", progress=45, runner_status="launching_camyla")
    invoke_meta = None
    err: CamylaBridgeError | None = None
    try:
        invoke_meta = run_camyla_pipeline(manifest, topic, work_dir)
    except CamylaBridgeError as exc:
        err = exc
        logger.warning("Camyla job %s failed: %s", job_id, exc)

    await update_cb(status="summarizing", progress=85, runner_status="packaging_result")
    result = _build_structured_result(job_id, manifest, topic, idea_preview, invoke_meta, literature_ctx, work_dir, err)

    out_path = work_dir / "auto_research_result.json"
    out_path.write_text(result.model_dump_json(by_alias=True), encoding="utf-8")
    result.artifacts.append({"type": "platform_result_json", "path": str(out_path)})

    if err:
        payload_out = result.model_dump(by_alias=True)
        await update_cb(status="failed", progress=100, error=f"[{err.code}] {err}", runner_status=err.code, result=payload_out)
        raise err

    payload_out = result.model_dump(by_alias=True)
    payload_out["invoke_meta"] = invoke_meta
    await update_cb(status="completed", progress=100, result=payload_out, runner_status=result.runner_status)
    return result
