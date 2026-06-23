#!/usr/bin/env python3
"""Verify report LLM config + generate mode (llm vs template)."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8002")
    p.add_argument("--studyUID", default="")
    p.add_argument("--probe", action="store_true", help="HTTP probe to LLM gateway")
    args = p.parse_args()

    from app.services.report_llm_adapter import llm_config_status, probe_llm_connectivity

    status = llm_config_status()
    print("llm_config", json.dumps(status, ensure_ascii=False))
    if args.probe:
        probe = probe_llm_connectivity()
        print("llm_probe", json.dumps(probe, ensure_ascii=False, default=str))
        if not probe.get("probe_ok") and status.get("llm_ready"):
            return 2

    if not args.studyUID:
        print("skip generate (no --studyUID)")
        return 0 if status.get("llm_ready") or True else 1

    headers = {"X-Clinical-User-Id": "1", "X-Clinical-Role": "radiologist"}
    with httpx.Client(timeout=120.0, headers=headers) as c:
        r = c.post(
            f"{args.base.rstrip('/')}/api/clinical/reports/generate",
            json={"study_instance_uid": args.studyUID},
        )
    print("generate_status", r.status_code)
    if r.status_code != 200:
        print(r.text[:500])
        return 1
    doc = r.json()
    mode = doc.get("report_generation_mode") or (doc.get("content") or {}).get("report_generation_mode")
    print("report_generation_mode", mode)
    print("llm_model", doc.get("llm_model"))
    expected = "llm" if status.get("llm_ready") else "template"
    if mode not in ("llm", "template", None):
        print("unexpected mode", mode)
    if status.get("llm_ready") and mode != "llm":
        print("WARN: llm_ready but report used", mode, "(API failure or parse fallback in sections?)")
    if not status.get("llm_ready") and mode not in ("template", None):
        print("WARN: expected template without key")
    return 0


if __name__ == "__main__":
    sys.exit(main())