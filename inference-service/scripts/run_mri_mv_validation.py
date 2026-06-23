#!/usr/bin/env python3
"""MV-* validation: BraTS FLAIR NIfTI → MRI contract JSON (no Orthanc)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mri_result_builder import build_mri_response
from mri_runner import run_mri_segmentation_from_nifti
from registry import resolve


def main() -> int:
    p = argparse.ArgumentParser(description="MRI MV validation (BraTS FLAIR NIfTI)")
    p.add_argument("--flair", required=True, help="Path to *flair.nii.gz")
    p.add_argument("--label", default=None, help="Optional BraTS seg label NIfTI")
    p.add_argument("--out-json", default=None, help="Write result JSON here")
    p.add_argument("--model-type", default="mri_brain_flair_3d")
    args = p.parse_args()

    entry = resolve(args.model_type)
    if not entry:
        print(f"ERROR: model_type not in registry: {args.model_type}", file=sys.stderr)
        return 2

    flair = Path(args.flair).resolve()
    import tempfile

    out_dir = Path(tempfile.mkdtemp(prefix="mri_mv_cli_"))
    opts: dict = {}
    if args.label:
        opts["label_nifti_path"] = str(Path(args.label).resolve())

    out_dir, meta = run_mri_segmentation_from_nifti(
        flair,
        out_dir,
        model_type=args.model_type,
        engine=entry.engine,
        options=opts,
    )
    method = meta.get("inference_method", "")
    source = "brats_label_reference_mv" if method == "brats_label_reference_mv" else "mri_mv_otsu_processing"
    result = build_mri_response(
        out_dir,
        study_instance_uid="mv.brats.sample.001",
        series_instance_uid="mv.brats.flair.series.001",
        model_type=args.model_type,
        source=source,
        engine=entry.engine,
        input_nifti_path=str(flair),
        validation_phase="mv_nifti",
        inference_method=method,
        extra_metrics={"preprocessing": meta, "mv_note": meta.get("note")},
    )
    result["metrics"]["source"] = source

    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.out_json:
        Path(args.out_json).write_text(text, encoding="utf-8")
        print(f"Wrote {args.out_json}", file=sys.stderr)

  # MV acceptance checks
    m = result.get("metrics") or {}
    ok = (
        m.get("model_type") == args.model_type
        and m.get("modality") == "MR"
        and result.get("overlay", {}).get("segments")
        and result.get("mask")
        and result.get("display_hints")
    )
    print(f"\nMV-* checks: {'PASS' if ok else 'FAIL'} inference_method={method}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())