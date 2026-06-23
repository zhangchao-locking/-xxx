"""Fetch US frame from platform native image URL (JPG/PNG)."""

from __future__ import annotations

import io
import logging

import httpx
from PIL import Image

logger = logging.getLogger(__name__)


def fetch_us_frame_from_native(
    study_instance_uid: str,
    series_instance_uid: str | None,
    options: dict | None,
) -> tuple[Image.Image, str, str]:
    opts = options or {}
    url = opts.get("native_image_url")
    if not url and opts.get("platform_api_url") and series_instance_uid:
        base = str(opts["platform_api_url"]).rstrip("/")
        url = f"{base}/api/clinical/us-images/{study_instance_uid}/{series_instance_uid}"
    if not url:
        raise RuntimeError(
            "US native image URL missing — series must use source_type=us_native_image"
        )
    logger.info("Fetching US native frame from %s", url)
    resp = httpx.get(url, timeout=120)
    resp.raise_for_status()
    img = Image.open(io.BytesIO(resp.content)).convert("RGB")
    seruid = series_instance_uid or ""
    return img, study_instance_uid, seruid
