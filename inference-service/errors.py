"""Classify inference failures for structured API responses."""

from __future__ import annotations


def classify_segment_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if any(x in msg for x in ("totalsegmentator", "enoent", "no such file or directory")):
        return "cli_missing"
    if any(x in msg for x in ("orthanc", "no study", "no series")):
        return "orthanc_fetch_failed"
    if any(x in msg for x in ("timeout", "timed out", "cli failed", "returncode")):
        return "model_execution_failed"
    return "model_execution_failed"


def error_detail(exc: Exception) -> dict | str:
    kind = classify_segment_error(exc)
    return {"message": str(exc), "error_kind": kind}
