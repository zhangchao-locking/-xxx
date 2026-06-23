import json
import sys
import time

import httpx

study = sys.argv[1]
series = sys.argv[2]
h = {"X-Clinical-User": "demo", "X-Clinical-Role": "radiologist"}
body = {
    "study_instance_uid": study,
    "series_instance_uid": series,
    "model_type": "mri_brain_flair_3d",
    "options": {"min_slices": 3},
}
r = httpx.post(
    "http://127.0.0.1:8002/api/clinical/segmentation/jobs",
    json=body,
    headers=h,
    timeout=60,
)
print("create", r.status_code)
r.raise_for_status()
tid = r.json()["id"]
print("task_id", tid)
for i in range(60):
    time.sleep(2)
    t = httpx.get(
        f"http://127.0.0.1:8002/api/clinical/segmentation/jobs/{tid}",
        headers=h,
        timeout=60,
    )
    j = t.json()
    print(i, j.get("status"), j.get("progress"), (j.get("error_message") or "")[:120])
    if j.get("status") in ("completed", "failed"):
        print(json.dumps(j, indent=2, ensure_ascii=False))
        sys.exit(0 if j.get("status") == "completed" else 1)
sys.exit(2)