#!/usr/bin/env python3
"""Run TN3K pipeline on one local image file."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INF = ROOT / "inference-service"
sys.path.insert(0, str(INF))
os.chdir(INF)


def main() -> int:
    import argparse
    from PIL import Image

    from us_tn3k.us_tn3k_runner import run_on_image

    p = argparse.ArgumentParser()
    p.add_argument("image", help="PNG/JPG path")
    p.add_argument("--model", default="us_thyroid_tn3k_nnunet")
    args = p.parse_args()
    img = Image.open(args.image)
    out = run_on_image(
        img,
        args.model,
        {"study_instance_uid": "1.2.3.demo", "series_instance_uid": "1.2.3.demo.1"},
    )
    print("keys", list(out.keys()))
    print("metrics", json.dumps(out.get("metrics"), ensure_ascii=False, indent=2))
    print("report_summary", json.dumps(out.get("report_summary"), ensure_ascii=False, indent=2))
    print("overlay regions", len((out.get("overlay") or {}).get("regions") or []))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FileNotFoundError as e:
        print(e)
        sys.exit(1)