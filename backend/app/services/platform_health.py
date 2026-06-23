"""Readiness probes for platform dependencies."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings


def _probe_postgres(db: Session) -> dict[str, Any]:
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)[:200]}


def _probe_orthanc() -> dict[str, Any]:
    s = get_settings()
    url = s.orthanc_url.rstrip("/") + "/system"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(url, auth=(s.orthanc_username, s.orthanc_password))
        if resp.status_code < 400:
            return {"status": "ok", "url": s.orthanc_url}
        return {"status": "error", "http_status": resp.status_code}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)[:200], "url": s.orthanc_url}


def _probe_inference() -> dict[str, Any]:
    s = get_settings()
    base = (s.segmentation_service_url or "").strip().rstrip("/")
    if not base:
        return {"status": "skipped", "detail": "segmentation_service_url not configured"}
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(base + "/health")
        if resp.status_code >= 400:
            return {"status": "error", "http_status": resp.status_code}
        data = resp.json() if resp.content else {}
        return {
            "status": "ok",
            "url": base,
            "mode": data.get("mode"),
            "cli_resolved": data.get("cli_resolved"),
            "cli_on_path": data.get("cli_on_path"),
        }
    except Exception as exc:
        return {"status": "error", "detail": str(exc)[:200], "url": base}


def build_readiness(db: Session) -> dict[str, Any]:
    s = get_settings()
    postgres = _probe_postgres(db)
    orthanc = _probe_orthanc()
    inference = _probe_inference()
    checks = {"postgres": postgres, "orthanc": orthanc, "inference": inference}
    all_ok = all(v.get("status") in ("ok", "skipped") for v in checks.values())
    inference_required = bool(s.segmentation_service_url)
    ready = postgres.get("status") == "ok" and orthanc.get("status") == "ok"
    if inference_required:
        ready = ready and inference.get("status") == "ok"
    return {
        "status": "ready" if ready else "degraded",
        "checks": checks,
        "config": {
            "segmentation_service_url": s.segmentation_service_url or None,
            "segmentation_fallback_stub": s.segmentation_fallback_stub,
            "ohif_viewer_base_url": s.ohif_viewer_base_url,
            "orthanc_url": s.orthanc_url,
        },
    }


def build_platform_status(db: Session) -> dict[str, Any]:
    readiness = build_readiness(db)
    return {
        "backend": {"status": "ok"},
        "ready": readiness["status"] == "ready",
        **readiness,
    }
