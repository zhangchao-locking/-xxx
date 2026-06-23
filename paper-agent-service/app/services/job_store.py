"""In-memory + file-backed job store."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings


class JobStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._ensure_dir()

    def _ensure_dir(self) -> None:
        get_settings().job_store_root.mkdir(parents=True, exist_ok=True)

    def _job_path(self, job_id: str) -> Path:
        return get_settings().job_store_root / f"{job_id}.json"

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:16]
        now = datetime.now(timezone.utc).isoformat()
        job = {
            "job_id": job_id,
            "status": "pending",
            "progress": 0,
            "payload": payload,
            "result": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
            "runner": payload.get("runner_type") or get_settings().default_runner,
        }
        with self._lock:
            self._jobs[job_id] = job
            self._persist(job_id, job)
        return job

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            if job_id in self._jobs:
                return self._jobs[job_id]
        path = self._job_path(job_id)
        if not path.exists():
            return None
        job = json.loads(path.read_text(encoding="utf-8"))
        with self._lock:
            self._jobs[job_id] = job
        return job

    def update(self, job_id: str, **fields: Any) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                path = self._job_path(job_id)
                if not path.exists():
                    return None
                job = json.loads(path.read_text(encoding="utf-8"))
                self._jobs[job_id] = job
            job.update(fields)
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            self._jobs[job_id] = job
            self._persist(job_id, job)
            return job

    def _persist(self, job_id: str, job: dict[str, Any]) -> None:
        self._job_path(job_id).write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")


job_store = JobStore()
