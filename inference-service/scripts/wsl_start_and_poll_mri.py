#!/usr/bin/env python3
"""Start inference on 8005 (if needed) and run MRI PV platform job to completion."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
STUDY = "1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081"
SERIES = "1.2.826.0.1.3680043.8.498.12145285431841230895080475872412871765"
BACKEND = "http://127.0.0.1:8002"
INFERENCE = "http://127.0.0.1:8005"
H = {"X-Clinical-User": "demo", "X-Clinical-Role": "radiologist"}


def check_inference() -> bool:
    try:
        r = httpx.get(f"{INFERENCE}/health", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


def main() -> int:
    print("backend health:", httpx.get(f"{BACKEND}/health", timeout=5).text)
    if not check_inference():
        print("inference not up; start manually in WSL:")
        print("  source /root/ts-venv39/bin/activate && cd inference-service")
        print("  INFERENCE_MODE=real ALLOW_FALLBACK_TO_MOCK=false uvicorn main:app --host 0.0.0.0 --port 8005")
        return 2
    print("inference health:", httpx.get(f"{INFERENCE}/health", timeout=10).text)
    alg = httpx.get(f"{INFERENCE}/v1/algorithms", timeout=10)
    print("algorithms:", alg.text[:600])
    body = {
        "study_instance_uid": STUDY,
        "series_instance_uid": SERIES,
        "model_type": "mri_brain_flair_3d",
        "options": {"min_slices": 3},
    }
    r = httpx.post(f"{BACKEND}/api/clinical/segmentation/jobs", json=body, headers=H, timeout=60)
    print("create job", r.status_code, r.text[:400])
    r.raise_for_status()
    tid = r.json()["id"]
    for i in range(90):
        time.sleep(2)
        t = httpx.get(f"{BACKEND}/api/clinical/segmentation/jobs/{tid}", headers=H, timeout=120)
        j = t.json()
        st = j.get("status")
        print(i, st, j.get("progress"), (j.get("error_message") or "")[:200])
        if st in ("completed", "failed"):
            out = Path(ROOT / "scripts" / f"mri_pv_job_{tid}_result.json")
            out.write_text(json.dumps(j, indent=2, ensure_ascii=False), encoding="utf-8")
            print("saved", out)
            return 0 if st == "completed" else 1
    return 3


if __name__ == "__main__":
    raise SystemExit(main())