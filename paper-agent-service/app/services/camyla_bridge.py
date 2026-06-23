"""Bridge platform dataset manifest -> Camyla platform launcher invocation."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings


class CamylaBridgeError(Exception):
    def __init__(self, code: str, message: str, detail: str | None = None):
        super().__init__(message)
        self.code = code
        self.detail = detail


def camyla_root() -> Path:
    return Path(get_settings().camyla_root).resolve()


def project_root() -> Path:
    return camyla_root().parent.parent


def platform_dir() -> Path:
    return camyla_root() / "platform"


def launch_script() -> Path:
    script = platform_dir() / "launch_platform.py"
    if not script.is_file():
        root = camyla_root()
        fallback = root / "launch_camyla.py"
        if fallback.is_file():
            return fallback
        raise CamylaBridgeError(
            "camyla_not_installed",
            f"Camyla platform launcher not found under {platform_dir()}",
        )
    return script


def config_file() -> Path:
    platform_cfg = platform_dir() / "config.platform.yaml"
    if platform_cfg.is_file():
        return platform_cfg
    root = camyla_root()
    for name in ("config.yaml", "config_example.yaml"):
        p = root / name
        if p.is_file():
            return p
    raise CamylaBridgeError("camyla_config_missing", "No Camyla config file found")


def ensure_camylanet_env(env: dict[str, str]) -> None:
    root = project_root()
    raw = root / "data" / "camylanet" / "raw"
    pre = root / "data" / "camylanet" / "preprocessed"
    res = root / "data" / "camylanet" / "results"
    for p in (raw, pre, res):
        p.mkdir(parents=True, exist_ok=True)
    env.setdefault("camylanet_raw", str(raw))
    env.setdefault("camylanet_preprocessed", str(pre))
    env.setdefault("camylanet_results", str(res))
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("OPENHANDS_SUPPRESS_BANNER", "1")
    env.setdefault(
        "CAMYLA_PLATFORM_PROPOSALS",
        str(platform_dir() / "proposals" / "platform_proposals.json"),
    )


def seed_platform_baselines(dataset_id: int = 905) -> None:
    seed_script = platform_dir() / "seed_baselines.py"
    if not seed_script.is_file():
        return
    subprocess.run(
        [sys.executable, str(seed_script), "--dataset-id", str(dataset_id)],
        cwd=str(project_root()),
        capture_output=True,
        text=True,
        check=False,
    )


def build_platform_idea(manifest: dict[str, Any], research_topic: str | None = None) -> dict[str, Any]:
    topic = research_topic or manifest.get("research_topic") or manifest.get("dataset_name") or "Medical segmentation"
    platform_dataset_id = 900 + int(manifest.get("dataset_id") or 0)
    sample_count = manifest.get("sample_count") or len(manifest.get("members") or [])
    camyla_input = manifest.get("camyla_input") or {}
    idea: dict[str, Any] = {
        "schema": "medimg.platform.camyla.idea.v2",
        "dataset": {
            "name": str(platform_dataset_id),
            "full_name": manifest.get("dataset_name") or topic,
            "abbreviation": manifest.get("dataset_code") or f"DS{manifest.get('dataset_id', 0)}",
            "description": topic,
            "dataset_id": platform_dataset_id,
            "configuration": "2d",
            "task_type": "segmentation",
            "modality": "CT",
            "image_dimension": "2D",
            "anatomical_region": "abdomen",
            "target_structure": "pancreas",
            "labels": {"background": 0, "pancreas": 1},
            "num_classes": 2,
            "num_samples": sample_count,
            "num_images": sample_count,
            "file_format": ".png",
        },
        "platform": {
            "platform_dataset_id": manifest.get("dataset_id"),
            "dataset_code": manifest.get("dataset_code"),
            "camyla_input_dir": camyla_input.get("input_dir"),
            "exported_sample_count": camyla_input.get("exported_sample_count"),
            "experiment_summaries": manifest.get("experiment_summaries") or [],
            "segmentation_eval_summary": manifest.get("segmentation_eval_summary"),
            "feature_summaries": manifest.get("feature_summaries") or [],
        },
    }
    if manifest.get("literature_context"):
        lit = manifest["literature_context"]
        idea["literature_context"] = {
            "related_work_summary": lit.get("related_work_summary") or "",
            "references": lit.get("references") or manifest.get("literature_refs") or [],
            "query": lit.get("query"),
        }
    return idea


def _collect_experiment_artifacts(idea_dir: Path) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    if not idea_dir.exists():
        return artifacts
    for rel in (
        "idea.json",
        "idea.md",
        "logs/0-platform_auto_research/manager.pkl",
        "logs/0-platform_auto_research/baseline_summary.json",
        "logs/0-platform_auto_research/research_summary.json",
        "logs/0-platform_auto_research/ablation_summary.json",
    ):
        p = idea_dir / rel
        if p.exists():
            artifacts.append({"type": rel.replace("/", "_"), "path": str(p)})
    return artifacts


def run_camyla_pipeline(manifest: dict[str, Any], research_topic: str | None, work_dir: Path) -> dict[str, Any]:
    script = launch_script()
    cfg = config_file()
    work_dir.mkdir(parents=True, exist_ok=True)

    platform_dataset_id = 900 + int(manifest.get("dataset_id") or 0)
    seed_platform_baselines(platform_dataset_id)

    idea = build_platform_idea(manifest, research_topic)
    ideas_dir = work_dir / "ideas"
    ideas_dir.mkdir(exist_ok=True)
    idea_path = ideas_dir / "platform_idea.json"
    idea_path.write_text(json.dumps([idea], ensure_ascii=False, indent=2), encoding="utf-8")

    cmd = [
        sys.executable,
        str(script),
        "--config",
        str(cfg.resolve()),
        "--load_ideas",
        str(idea_path.resolve()),
        "--idea_idx",
        "0",
        "--skip_writeup",
        "--skip_review",
    ]
    mode = (manifest.get("camyla_mode") or "debug_baseline").lower()
    if mode != "full":
        cmd.append("--debug-baseline")

    env = {**os.environ, "CAMYLA_PLATFORM_MANIFEST": json.dumps(manifest, ensure_ascii=False)}
    if mode in ("debug_baseline", "baseline_only", "with_literature", "full"):
        env["CAMYLA_PLATFORM_MODE"] = mode
    ensure_camylanet_env(env)

    started = datetime.now(timezone.utc).isoformat()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(camyla_root()),
            capture_output=True,
            text=True,
            timeout=900,
            env=env,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired as exc:
        raise CamylaBridgeError(
            "camyla_timeout",
            "Camyla subprocess exceeded timeout (900s)",
            detail=(exc.stdout or "")[:1000] if exc.stdout else None,
        ) from exc
    except FileNotFoundError as exc:
        raise CamylaBridgeError("camyla_python_missing", f"Python executable not found: {sys.executable}") from exc

    finished = datetime.now(timezone.utc).isoformat()
    stdout_full = proc.stdout or ""
    stderr_full = proc.stderr or ""
    stdout_tail = stdout_full[-6000:]
    stderr_tail = stderr_full[-6000:]

    idea_dir: Path | None = None
    for line in stdout_full.splitlines():
        if line.startswith("PLATFORM_IDEA_DIR="):
            rel = line.split("=", 1)[1].strip()
            idea_dir = (camyla_root() / rel).resolve()
            break
        if "EXPERIMENT COMPLETED SUCCESSFULLY" in line:
            continue
    if idea_dir is None:
        for line in stdout_full.splitlines():
            if line.strip().startswith("Output dir:"):
                rel = line.split(":", 1)[1].strip()
                idea_dir = (camyla_root() / rel).resolve()
                break

    completed = proc.returncode == 0 and "EXPERIMENT COMPLETED SUCCESSFULLY" in stdout_full

    if not completed:
        detail = stderr_tail or stdout_tail
        code = "camyla_subprocess_failed"
        if "No module named 'camylanet'" in detail:
            code = "camylanet_missing"
        elif "No module named 'openhands" in detail:
            code = "openhands_missing"
        elif "OPENROUTER" in detail or "api_key" in detail.lower():
            code = "camyla_llm_config_missing"
        raise CamylaBridgeError(
            code,
            f"Camyla exited with code {proc.returncode}",
            detail=detail,
        )

    artifacts = _collect_experiment_artifacts(idea_dir) if idea_dir else []
    artifacts.append({"type": "idea_json", "path": str(idea_path)})
    artifacts.append({"type": "config", "path": str(cfg)})

    return {
        "runner_status": "camyla_completed",
        "started_at": started,
        "finished_at": finished,
        "return_code": proc.returncode,
        "idea_path": str(idea_path),
        "config_path": str(cfg),
        "experiment_dir": str(idea_dir) if idea_dir else None,
        "stdout_tail": stdout_tail,
        "stderr_tail": stderr_tail,
        "command": cmd,
        "camyla_mode": mode,
        "artifacts": artifacts,
    }
