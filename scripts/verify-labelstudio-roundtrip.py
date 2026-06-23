#!/usr/bin/env python3
"""Minimal LabelStudio launch + import skeleton (no real LS required)."""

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
        launch = c.post(
            f"{base}/api/clinical/annotation-external/launch",
            json={
                "study_instance_uid": args.studyUID,
                "series_instance_uid": args.seriesUID or None,
            },
        )
        print("launch", launch.status_code)
        if launch.status_code != 200:
            print(launch.text[:500])
            return 1
        data = launch.json()
        sid = data["session_id"]
        print("session_id", sid, "prelabel", data.get("prelabel_available"))
        print("task", data.get("labelstudio_task"))

        imp = c.post(
            f"{base}/api/clinical/annotation-external/import",
            json={
                "session_id": sid,
                "payload": {
                    "format": "medimg.labelstudio.v1",
                    "results": [{"label": "test_region", "type": "region", "value": {}}],
                },
            },
        )
        print("import", imp.status_code, imp.text[:300] if imp.status_code != 200 else json.dumps(imp.json()))
        return 0 if imp.status_code == 200 else 2


if __name__ == "__main__":
    sys.exit(main())