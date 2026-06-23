"""Label Studio REST client — isolated from routes; extend when real API samples arrive."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class LabelStudioClientConfig:
    base_url: str
    api_token: str
    project_id: str | None
    task_api_path: str

    @property
    def can_create_task(self) -> bool:
        return bool(self.base_url and self.api_token and self.project_id)


def get_labelstudio_client_config() -> LabelStudioClientConfig:
    s = get_settings()
    base = (s.label_studio_url or "").strip().rstrip("/")
    token = (s.label_studio_api_token or "").strip()
    project = (s.label_studio_project_id or "").strip() or None
    path = (s.label_studio_task_api_path or "/api/tasks").strip()
    if not path.startswith("/"):
        path = "/" + path
    return LabelStudioClientConfig(
        base_url=base,
        api_token=token,
        project_id=project,
        task_api_path=path,
    )


def build_task_open_url(
    base_url: str,
    *,
    external_task_id: str | int | None,
    external_project_id: str | None = None,
) -> str | None:
    if not base_url or external_task_id is None:
        return None
    tid = str(external_task_id)
    if external_project_id:
        return f"{base_url}/projects/{external_project_id}/data?task={tid}"
    return f"{base_url}/tasks/{tid}"


@dataclass
class LabelStudioTaskCreateResult:
    created: bool
    mode: str  # "api" | "degraded"
    external_task_id: str | None = None
    external_project_id: str | None = None
    error: str | None = None
    raw_response: dict[str, Any] | None = None


def create_task(
    task_payload: dict[str, Any],
    *,
    config: LabelStudioClientConfig | None = None,
) -> LabelStudioTaskCreateResult:
    """
    POST task to Label Studio when token + project_id configured.
    task_payload should follow medimg.labelstudio.task.v1 (data + optional predictions).
    """
    cfg = config or get_labelstudio_client_config()
    if not cfg.can_create_task:
        return LabelStudioTaskCreateResult(
            created=False,
            mode="degraded",
            external_project_id=cfg.project_id,
            error="missing LABEL_STUDIO_API_TOKEN or LABEL_STUDIO_PROJECT_ID",
        )

    ls_body: dict[str, Any] = {"data": task_payload.get("data") or {}}
    preds = task_payload.get("predictions")
    if isinstance(preds, list) and preds:
        ls_body["predictions"] = preds
    meta = task_payload.get("meta")
    if isinstance(meta, dict):
        ls_body["meta"] = meta

    url = f"{cfg.base_url}{cfg.task_api_path}"
    headers = {
        "Authorization": f"Token {cfg.api_token}",
        "Content-Type": "application/json",
    }
    params: dict[str, str] = {}
    if cfg.project_id:
        params["project"] = cfg.project_id

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=ls_body, headers=headers, params=params or None)
        if resp.status_code >= 400:
            return LabelStudioTaskCreateResult(
                created=False,
                mode="api",
                external_project_id=cfg.project_id,
                error=f"HTTP {resp.status_code}: {resp.text[:500]}",
            )
        data = resp.json() if resp.content else {}
        task_id = data.get("id") or data.get("task_id")
        return LabelStudioTaskCreateResult(
            created=task_id is not None,
            mode="api",
            external_task_id=str(task_id) if task_id is not None else None,
            external_project_id=str(data.get("project") or cfg.project_id),
            raw_response=data if isinstance(data, dict) else None,
        )
    except Exception as e:
        logger.warning("Label Studio create_task failed: %s", e)
        return LabelStudioTaskCreateResult(
            created=False,
            mode="api",
            external_project_id=cfg.project_id,
            error=str(e)[:500],
        )