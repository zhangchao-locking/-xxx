#!/usr/bin/env python3
"""Check brain_lesion_demo in algorithm list and optional segment smoke."""

import argparse
import json
import sys

import httpx


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--inference", default="http://127.0.0.1:8005")
    p.add_argument("--platform", default="http://127.0.0.1:8002")
    p.add_argument("--studyUID", default="")
    p.add_argument("--segment", action="store_true")
    args = p.parse_args()

    with httpx.Client(timeout=60.0) as c:
        r = c.get(f"{args.inference.rstrip('/')}/v1/algorithms")
    print("algorithms", r.status_code)
    if r.status_code != 200:
        print(r.text[:400])
        return 1
    algs = r.json().get("algorithms") or []
    bl = next((a for a in algs if a.get("model_type") == "brain_lesion_demo"), None)
    print("brain_lesion_demo", json.dumps(bl, ensure_ascii=False) if bl else "MISSING")
    if not bl:
        return 2

    if not args.segment or not args.studyUID:
        return 0

    h = {"X-Clinical-User-Id": "1", "X-Clinical-Role": "radiologist"}
    with httpx.Client(timeout=300.0, headers=h) as c:
        job = c.post(
            f"{args.platform.rstrip('/')}/api/clinical/segmentation/jobs",
            json={
                "study_instance_uid": args.studyUID,
                "model_type": "brain_lesion_demo",
            },
        )
    print("job", job.status_code, job.text[:300] if job.status_code != 200 else job.json().get("id"))
    return 0 if job.status_code == 200 else 3


if __name__ == "__main__":
    sys.exit(main())