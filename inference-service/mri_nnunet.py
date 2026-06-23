"""nnU-Net v2 inference hook for MRI brain FLAIR (P1).

Expects a trained nnU-Net v2 model folder (DatasetXXX/Trainer__plans/fold_0/checkpoint_final.pth
or nnUNet_results layout). Requires optional deps: nnunetv2, torch — install in WSL venv when weights available.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

import nibabel as nib
import numpy as np

logger = logging.getLogger(__name__)


def validate_model_dir(model_dir: Path) -> None:
    """Raise FileNotFoundError with explicit message if layout is not a usable nnU-Net model dir."""
    if not model_dir.is_dir():
        raise FileNotFoundError(
            f"MRI_NNUNET_MODEL_DIR not found or not a directory: {model_dir}. "
            "Set MRI_NNUNET_MODEL_DIR to nnU-Net v2 trained model folder, or use options.allow_pv_otsu_fallback=true for PV Otsu."
        )
    markers = list(model_dir.rglob("checkpoint_final.pth")) + list(model_dir.rglob("*.pth"))
    plans = list(model_dir.rglob("plans.json"))
    if not markers and not plans:
        raise FileNotFoundError(
            f"MRI_NNUNET_MODEL_DIR exists but no checkpoint_final.pth / plans.json under {model_dir}. "
            "Download or train nnU-Net weights before enabling real inference."
        )


def run_nnunet_predict(
    flair_nifti: Path,
    output_dir: Path,
    model_dir: Path,
) -> str:
    """
    Run nnU-Net v2 predict. Returns inference_method tag for metrics.
    Raises RuntimeError if nnunetv2 CLI not installed.
    """
    validate_model_dir(model_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    input_dir = output_dir / "_nnunet_in"
    pred_dir = output_dir / "_nnunet_out"
    if input_dir.exists():
        shutil.rmtree(input_dir, ignore_errors=True)
    if pred_dir.exists():
        shutil.rmtree(pred_dir, ignore_errors=True)
    input_dir.mkdir(parents=True)
    pred_dir.mkdir(parents=True)
    # nnU-Net expects case_0000.nii.gz
    shutil.copy2(flair_nifti, input_dir / "case_0000_0000.nii.gz")

    cmd = [
        "nnUNetv2_predict",
        "-i",
        str(input_dir),
        "-o",
        str(pred_dir),
        "-d",
        str(model_dir),
        "-f",
        "0",
        "-chk",
        "checkpoint_final.pth",
    ]
    # If model_dir is full results path, -d may need dataset id — user can override via env in P1+
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    except FileNotFoundError as exc:
        raise RuntimeError(
            "nnUNetv2_predict not on PATH. Install: pip install nnunetv2 torch; "
            f"model_dir={model_dir}"
        ) from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"nnUNetv2_predict failed (code {proc.returncode}): {proc.stderr[:1500]}"
        )

    preds = list(pred_dir.glob("*.nii.gz"))
    if not preds:
        raise RuntimeError(f"nnU-Net produced no NIfTI in {pred_dir}")

    ref = nib.load(str(flair_nifti))
    pred_img = nib.load(str(preds[0]))
    pred_data = np.asanyarray(pred_img.dataobj)
    # Export BraTS-like binary masks for SEG builder
    for value, name in [(1, "necrotic_core"), (2, "edema"), (4, "enhancing_tumor")]:
        m = pred_data == value
        if np.any(m):
            out = nib.Nifti1Image(m.astype(np.uint8), ref.affine, ref.header)
            nib.save(out, str(output_dir / f"{name}.nii.gz"))
    if not list(output_dir.glob("*.nii.gz")):
        # single-label: whole tumor
        wt = pred_data > 0
        nib.save(
            nib.Nifti1Image(wt.astype(np.uint8), ref.affine, ref.header),
            str(output_dir / "tumor_whole.nii.gz"),
        )
    logger.info("nnU-Net predict OK model_dir=%s", model_dir)
    return "nnunet_v2_predict"


def resolve_configured_model_dir(options: dict) -> Path | None:
    from config import get_settings

    s = get_settings()
    raw = (options.get("nnunet_model_dir") or options.get("weights_path") or s.mri_nnunet_model_dir or "").strip()
    if not raw:
        return None
    return Path(raw).resolve()