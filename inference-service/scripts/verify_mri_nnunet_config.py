#!/usr/bin/env python3
"""P1: verify MRI_NNUNET_MODEL_DIR resolution and explicit errors (no silent Otsu)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mri_nnunet import resolve_configured_model_dir, validate_model_dir


def main() -> int:
    p = resolve_configured_model_dir({})
    print("resolve (empty options):", p)
    if p is None:
        print("OK: no model dir -> runner requires allow_pv_otsu_fallback or MRI_NNUNET_MODEL_DIR")
    fake = Path("/tmp/nonexistent_nnunet_model_dir_test")
    try:
        validate_model_dir(fake)
        print("FAIL: should have raised")
        return 1
    except FileNotFoundError as e:
        print("OK validate missing dir:", str(e)[:120])
    flair = ROOT / "testdata/brats_mv_sample/BraTS-MV-SAMPLE-flair.nii.gz"
    if not flair.is_file():
        print("skip runner test: no flair sample")
        return 0
    from mri_runner import run_mri_segmentation_from_nifti
    import tempfile

    out = Path(tempfile.mkdtemp(prefix="nnunet_cfg_"))
    try:
        run_mri_segmentation_from_nifti(
            flair, out, model_type="mri_brain_flair_3d", engine="nnunet_mri_brain", options={}
        )
        print("FAIL: expected RuntimeError without model dir / fallback")
        return 1
    except RuntimeError as e:
        print("OK no fallback:", str(e)[:200])
    out2 = Path(tempfile.mkdtemp(prefix="nnunet_otsu_"))
    _, meta = run_mri_segmentation_from_nifti(
        flair,
        out2,
        model_type="mri_brain_flair_3d",
        engine="nnunet_mri_brain",
        options={"allow_pv_otsu_fallback": True},
    )
    print("OK otsu fallback:", meta.get("inference_method"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())