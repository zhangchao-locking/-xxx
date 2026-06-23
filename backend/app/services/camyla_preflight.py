"""Camyla runtime dependency preflight for platform."""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.core.config import get_settings

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _check_import(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def camyla_preflight() -> dict[str, Any]:
    settings = get_settings()
    camyla_root = (PROJECT_ROOT / "external" / "camyla").resolve()
    platform_launcher = camyla_root / "platform" / "launch_platform.py"
    checks: dict[str, Any] = {
        "camyla_root": str(camyla_root),
        "platform_launcher": platform_launcher.is_file(),
        "python": sys.executable,
        "camylanet": _check_import("camylanet"),
        "openhands": _check_import("openhands"),
        "torch": _check_import("torch"),
        "label_studio_url": bool((settings.label_studio_url or "").strip()),
        "paper_agent_url": bool((settings.paper_generation_service_url or "").strip()),
        "literature_url": bool((settings.literature_service_url or "").strip()),
    }
    for key in ("camylanet_raw", "camylanet_preprocessed", "camylanet_results"):
        checks[key] = bool(os.environ.get(key) or (PROJECT_ROOT / "data" / "camylanet" / key.replace("camylanet_", "")).exists())

    api_keys = {
        "OPENROUTER_API_KEY": bool(os.environ.get("OPENROUTER_API_KEY")),
        "DASHSCOPE_API_KEY": bool(os.environ.get("DASHSCOPE_API_KEY")),
    }
    checks["llm_api_keys"] = api_keys
    checks["gpu_available"] = False
    if checks["torch"]:
        try:
            import torch

            checks["gpu_available"] = torch.cuda.is_available()
            checks["gpu_count"] = torch.cuda.device_count() if torch.cuda.is_available() else 0
        except Exception:
            pass

    checks["wsl_available"] = shutil.which("wsl") is not None
    if checks["wsl_available"]:
        try:
            proc = subprocess.run(
                ["wsl", "-e", "bash", "-lc", "python3 --version"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            checks["wsl_python"] = (proc.stdout or proc.stderr or "").strip()[:80]
        except Exception as exc:
            checks["wsl_python"] = f"error: {exc}"

    ready = checks["platform_launcher"] and checks["camylanet"] and checks["openhands"]
    return {
        "schema": "medimg.research.camyla.preflight.v1",
        "ready_for_platform_completed": ready,
        "checks": checks,
        "recommended_mode": "debug_baseline" if ready else "unavailable",
        "modes": ["debug_baseline", "baseline_only", "with_literature", "full"],
    }
