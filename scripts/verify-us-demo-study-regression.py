#!/usr/bin/env python3
"""Regression for fixed synthetic US demo study (5~6 DICOM) — weights + optional platform job."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INF = ROOT / "inference-service"
sys.path.insert(0, str(INF))


def read_study_uid(manifest: Path) -> str | None:
    if not manifest.is_file():
        return None
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if line.startswith("study_uid="):
            return line.split("=", 1)[1].strip()
    m = re.search(r"1\.2\.\d+[\d.]+", manifest.read_text(encoding="utf-8"))
    return m.group(0) if m else None


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", default=str(ROOT / "data" / "synthetic-us-dicom" / "manifest.txt"))
    p.add_argument("--platform", default="http://127.0.0.1:8002")
    p.add_argument("--inference", default="http://127.0.0.1:8005")
    p.add_argument("--segment", action="store_true")
    args = p.parse_args()

    manifest = Path(args.manifest)
    dicom_dir = manifest.parent
    dcms = sorted(dicom_dir.glob("*.dcm"))
    print("dicom_count", len(dcms), "dir", dicom_dir)
    if dcms:
        for f in dcms[:8]:
            print(" -", f.name)
    else:
        print("warn: no .dcm in", dicom_dir, "(run convert-us-images-to-dicom.py first)")

    study_uid = read_study_uid(manifest)
    print("study_uid", study_uid or "(missing manifest)")

    from us_tn3k.us_tn3k_loader import weights_status

    st = weights_status("nnunet")
    print("nnunet_weights", st)
    if not st.get("weights_ready"):
        print("FAIL: configure US_TN3K_ROOT_DIR for real nnUNet run")
        return 1

    import httpx

    with httpx.Client(timeout=15.0) as c:
        r = c.get(f"{args.inference.rstrip('/')}/v1/algorithms")
    if r.status_code == 200:
        nn = next(
            (a for a in r.json().get("algorithms") or [] if a.get("model_type") == "us_thyroid_tn3k_nnunet"),
            None,
        )
        print("registry nnunet", nn)

    if args.segment and study_uid:
        h = {"X-Clinical-User-Id": "1", "X-Clinical-Role": "radiologist"}
        with httpx.Client(timeout=600.0, headers=h) as c:
            job = c.post(
                f"{args.platform.rstrip('/')}/api/clinical/segmentation/jobs",
                json={"study_instance_uid": study_uid, "model_type": "us_thyroid_tn3k_nnunet"},
            )
        print("platform_job", job.status_code, job.text[:300])
        return 0 if job.status_code == 200 else 2

    print("OK: weights ready; use --segment with platform up for full chain")
    return 0


if __name__ == "__main__":
    sys.exit(main())