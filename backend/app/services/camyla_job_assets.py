"""Persist Camyla auto_research job assets under data/camyla_jobs/<platform_job_id>/."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
JOBS_ROOT = PROJECT_ROOT / "data" / "camyla_jobs"


def job_root(platform_job_id: str) -> Path:
    return JOBS_ROOT / platform_job_id


def persist_job_assets(
    platform_job_id: str,
    *,
    job_id: str,
    status: str,
    runner_status: str,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, str]:
    root = job_root(platform_job_id)
    output_dir = root / "output"
    logs_dir = root / "logs"
    output_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    result_path = output_dir / "result.json"
    if result:
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    artifacts_manifest: list[dict[str, Any]] = []
    if result:
        for art in result.get("artifacts") or []:
            if isinstance(art, dict):
                artifacts_manifest.append(art)
        exp_dir = (result.get("run_summary") or {}).get("experiment_dir")
        if exp_dir:
            artifacts_manifest.append({"type": "camyla_experiment_dir", "path": exp_dir})

    artifacts_path = output_dir / "artifacts_manifest.json"
    artifacts_path.write_text(json.dumps(artifacts_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    output_manifest = {
        "schema": "medimg.camyla.output.manifest.v1",
        "platform_job_id": platform_job_id,
        "paper_agent_job_id": job_id,
        "status": status,
        "runner_status": runner_status,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "result_path": str(result_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "artifacts_manifest_path": str(artifacts_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "error": error,
    }
    out_manifest_path = output_dir / "output_manifest.json"
    out_manifest_path.write_text(json.dumps(output_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    if result and result.get("logs_tail"):
        (logs_dir / "logs_tail.txt").write_text(str(result["logs_tail"]), encoding="utf-8")

    return {
        "job_root": str(root.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "result_path": output_manifest["result_path"],
        "output_manifest_path": str(out_manifest_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
    }


def load_job_assets(platform_job_id: str) -> dict[str, Any] | None:
    out_manifest = job_root(platform_job_id) / "output" / "output_manifest.json"
    if not out_manifest.is_file():
        return None
    meta = json.loads(out_manifest.read_text(encoding="utf-8"))
    result_path = job_root(platform_job_id) / "output" / "result.json"
    if result_path.is_file():
        meta["result"] = json.loads(result_path.read_text(encoding="utf-8"))
    return meta
