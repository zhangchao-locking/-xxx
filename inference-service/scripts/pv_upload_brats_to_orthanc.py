#!/usr/bin/env python3
"""PV: upload BraTS-sample NIfTI as synthetic MR DICOM study to Orthanc."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nifti_to_mr_dicom import upload_nifti_flair_study_to_orthanc
from orthanc_client import OrthancClient


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--flair",
        default=str(ROOT / "testdata/brats_mv_sample/BraTS-MV-SAMPLE-flair.nii.gz"),
    )
    p.add_argument("--out-json", default=None)
    args = p.parse_args()
    flair = Path(args.flair).resolve()
    if not flair.is_file():
        print(f"Missing {flair}", file=sys.stderr)
        return 1
    orthanc = OrthancClient()
    meta = upload_nifti_flair_study_to_orthanc(flair, orthanc)
    text = json.dumps(meta, indent=2)
    print(text)
    if args.out_json:
        Path(args.out_json).write_text(text, encoding="utf-8")
    print(f"\nUse studyUID={meta['study_instance_uid']} for platform MRI job", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())