#!/usr/bin/env python3
"""US TN3K: algorithms list + optional platform segmentation job + report draft."""

import argparse
import json
import sys

import httpx


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--platform", default="http://127.0.0.1:8002")
    p.add_argument("--inference", default="http://127.0.0.1:8005")
    p.add_argument("--studyUID", default="")
    p.add_argument("--segment", action="store_true")
    p.add_argument("--report", action="store_true")
    args = p.parse_args()

    h = {"X-Clinical-User-Id": "1", "X-Clinical-Role": "radiologist"}

    with httpx.Client(timeout=30.0, headers=h) as c:
        r = c.get(f"{args.platform.rstrip('/')}/api/clinical/segmentation/algorithms")
    print("platform algorithms", r.status_code)
    if r.status_code == 200:
        algs = r.json().get("algorithms") or []
        us = [a for a in algs if str(a.get("model_type", "")).startswith("us_thyroid")]
        print("us_algorithms", json.dumps(us, ensure_ascii=False, indent=2))
        if not us:
            print("warn: no US algorithms in platform list (inference down?)")

    with httpx.Client(timeout=15.0) as c:
        ri = c.get(f"{args.inference.rstrip('/')}/v1/algorithms")
    if ri.status_code == 200:
        us2 = [a for a in ri.json().get("algorithms") or [] if "us_thyroid" in a.get("model_type", "")]
        print("inference us", us2)

    if not args.studyUID:
        print("skip job/report (no --studyUID)")
        return 0 if r.status_code == 200 else 1

    if args.segment:
        with httpx.Client(timeout=600.0, headers=h) as c:
            job = c.post(
                f"{args.platform.rstrip('/')}/api/clinical/segmentation/jobs",
                json={
                    "study_instance_uid": args.studyUID,
                    "model_type": "us_thyroid_tn3k_nnunet",
                },
            )
        print("job", job.status_code, job.text[:400])
        if job.status_code != 200:
            return 2
        jid = job.json().get("id")
        with httpx.Client(timeout=30.0, headers=h) as c:
            st = c.get(f"{args.platform.rstrip('/')}/api/clinical/segmentation/jobs/{jid}")
        print("job status", st.json().get("status"), st.json().get("result", {}) and "has result")

    if args.report:
        with httpx.Client(timeout=120.0, headers=h) as c:
            rep = c.post(
                f"{args.platform.rstrip('/')}/api/clinical/reports/generate",
                json={
                    "study_instance_uid": args.studyUID,
                    "template_code": "us_thyroid_v1",
                },
            )
        print("report", rep.status_code)
        if rep.status_code == 200:
            doc = rep.json()
            mode = (doc.get("content") or {}).get("report_generation_mode")
            print("report_id", doc.get("id"), "mode", mode)
            print("html_snip", (doc.get("content_html") or "")[:200])
        else:
            print(rep.text[:400])
            return 3

    return 0


if __name__ == "__main__":
    sys.exit(main())