"""Fetch first US instance from Orthanc as PIL image."""

from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


def fetch_us_frame_pil(orthanc, study_instance_uid: str, series_instance_uid: str | None) -> tuple[Image.Image, str, str]:
    """Returns (RGB PIL, study_uid, series_uid)."""
    study_id = orthanc.find_study_orthanc_id(study_instance_uid)
    study = orthanc.get_study(study_id)
    series_ids: list[str] = study.get("Series") or []
    if not series_ids:
        raise RuntimeError(f"No series in study {study_instance_uid}")

    chosen = None
    chosen_suid = ""
    if series_instance_uid:
        for sid in series_ids:
            detail = orthanc.get_series(sid)
            suid = (detail.get("MainDicomTags") or {}).get("SeriesInstanceUID", "")
            if suid == series_instance_uid:
                chosen = sid
                chosen_suid = suid
                break
        if not chosen:
            raise RuntimeError(f"Series {series_instance_uid} not in study")
    else:
        us_list = []
        for sid in series_ids:
            detail = orthanc.get_series(sid)
            mod = (detail.get("MainDicomTags") or {}).get("Modality", "")
            if mod == "US":
                n = len(detail.get("Instances") or [])
                us_list.append((n, sid, detail))
        if us_list:
            us_list.sort(key=lambda x: x[0], reverse=True)
            _, chosen, detail = us_list[0]
            chosen_suid = (detail.get("MainDicomTags") or {}).get("SeriesInstanceUID", "")
        else:
            sid = series_ids[0]
            detail = orthanc.get_series(sid)
            chosen = sid
            chosen_suid = (detail.get("MainDicomTags") or {}).get("SeriesInstanceUID", "")
            logger.warning("No US modality series; using first series")

    series = orthanc.get_series(chosen)
    instances: list[str] = series.get("Instances") or []
    if not instances:
        raise RuntimeError("US series has no instances")

    instance_id = instances[0]
    base = orthanc.base_url
    auth = orthanc.auth
    url = f"{base}/instances/{instance_id}/file"
    resp = httpx.get(url, auth=auth, timeout=120)
    resp.raise_for_status()
    raw = resp.content

    try:
        import pydicom

        ds = pydicom.dcmread(io.BytesIO(raw))
        arr = ds.pixel_array
        if getattr(ds, "PhotometricInterpretation", "") == "MONOCHROME1":
            arr = np.max(arr) - arr
        if arr.ndim == 3:
            arr = arr[..., 0]
        arr = arr.astype(np.float32)
        slope = float(getattr(ds, "RescaleSlope", 1) or 1)
        intercept = float(getattr(ds, "RescaleIntercept", 0) or 0)
        arr = arr * slope + intercept
        lo, hi = np.percentile(arr, 1), np.percentile(arr, 99)
        if hi > lo:
            arr = (arr - lo) / (hi - lo) * 255.0
        arr = np.clip(arr, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr).convert("RGB")
    except Exception as e:
        logger.warning("pydicom decode failed (%s), trying PIL", e)
        img = Image.open(io.BytesIO(raw)).convert("RGB")

    return img, study_instance_uid, chosen_suid