from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.config import get_settings
from app.runners.camyla_runner import run_camyla_job
from app.runners.outline_runner import run_outline_job
from app.services.camyla_bridge import CamylaBridgeError
from app.services.job_store import job_store
from app.services.paper_generator import run_stub_job

logger = logging.getLogger(__name__)


def _run_job_sync(job_id: str) -> None:
    job = job_store.get(job_id)
    if not job:
        return

    async def update_cb(**fields: Any) -> None:
        job_store.update(job_id, **fields)

    async def _run() -> None:
        try:
            runner = (job.get("payload") or {}).get("runner_type") or job.get("runner") or get_settings().default_runner
            if runner == "camyla":
                await run_camyla_job(job, update_cb)
            elif runner == "outline":
                await run_outline_job(job, update_cb)
            elif runner == "stub":
                await run_stub_job(job, update_cb)
            else:
                await run_outline_job(job, update_cb)
        except CamylaBridgeError as exc:
            logger.warning("Camyla job %s failed: %s", job_id, exc)
            job_store.update(job_id, status="failed", error=f"[{exc.code}] {exc}", progress=100, runner_status=exc.code)
        except Exception as exc:
            logger.exception("Paper job %s failed", job_id)
            job_store.update(job_id, status="failed", error=str(exc)[:1000], progress=100)

    asyncio.run(_run())


def enqueue_job(job_id: str) -> None:
    import threading

    t = threading.Thread(target=_run_job_sync, args=(job_id,), daemon=True)
    t.start()


def enqueue_camyla_job(job_id: str) -> None:
    enqueue_job(job_id)
