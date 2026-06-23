#!/usr/bin/env python3
"""Minimal check: report structured_input contains annotation_summary after generate."""

import argparse
import json
import sys

import httpx

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8002")
    p.add_argument("--studyUID", required=True)
    p.add_argument("--seriesUID", default="")
    args = p.parse_args()
    base = args.base.rstrip("/")
    headers = {"X-Clinical-User-Id": "1", "X-Clinical-Role": "radiologist"}

    with httpx.Client(timeout=60.0, headers=headers) as c:
        rec = c.get(
            f"{base}/api/clinical/reports/annotation-recommendation",
            params={"studyUID": args.studyUID, "seriesUID": args.seriesUID or None},
        )
        print("recommendation", rec.status_code)
        if rec.status_code != 200:
            print(rec.text[:500])
            return 1

        gen = c.post(
            f"{base}/api/clinical/reports/generate",
            json={
                "study_instance_uid": args.studyUID,
                "extra_context": {"series_instance_uid": args.seriesUID} if args.seriesUID else None,
            },
        )
        print("generate", gen.status_code)
        if gen.status_code != 200:
            print(gen.text[:500])
            return 1
        doc = gen.json()
        si = doc.get("structured_input") or {}
        ok = "annotation_summary" in si or "annotation_context" in si
        print("annotation_version_ids", doc.get("annotation_version_ids"))
        print("has annotation_summary", "annotation_summary" in si)
        if si.get("annotation_summary"):
            print("summary", json.dumps(si["annotation_summary"], ensure_ascii=False)[:400])
        return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())