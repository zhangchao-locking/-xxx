"""Proxy / fallback algorithm list for clinical workbench."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings

_FALLBACK = [
    {
        "model_type": "default_organ",
        "modality": "CT",
        "engine": "totalsegmentator",
        "adapter": "ct",
        "enabled": True,
        "description": "默认器官分割（TotalSegmentator 链路）",
    },
    {
        "model_type": "spine_seg_demo",
        "modality": "CT",
        "engine": "demo",
        "adapter": "ct",
        "enabled": False,
        "description": "专科示例：脊柱（占位，未启用）",
    },
    {
        "model_type": "brain_lesion_demo",
        "modality": "MR",
        "engine": "demo",
        "adapter": "mri",
        "enabled": False,
        "description": "专科示例：脑病灶（占位，未启用）",
    },
]


def list_segmentation_algorithms() -> dict[str, Any]:
    settings = get_settings()
    base = (settings.segmentation_service_url or "").strip().rstrip("/")
    if base:
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(f"{base}/v1/algorithms")
            if resp.status_code < 400:
                data = resp.json()
                if isinstance(data, dict) and isinstance(data.get("algorithms"), list):
                    return {"source": "inference_service", "algorithms": data["algorithms"]}
        except Exception:
            pass
    enabled = [a for a in _FALLBACK if a.get("enabled")]
    return {"source": "fallback", "algorithms": enabled or _FALLBACK[:1]}