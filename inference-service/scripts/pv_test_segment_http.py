import json
import sys

import httpx

study = sys.argv[1] if len(sys.argv) > 1 else ""
series = sys.argv[2] if len(sys.argv) > 2 else ""
body = {
    "study_instance_uid": study,
    "series_instance_uid": series,
    "model_type": "mri_brain_flair_3d",
    "options": {},
}
r = httpx.post("http://127.0.0.1:8005/v1/segment", json=body, timeout=300)
print(r.status_code)
print(json.dumps(r.json(), indent=2, ensure_ascii=False)[:4000])