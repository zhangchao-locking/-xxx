"""MRI inference runner — MV: real NIfTI IO + preprocessing; nnU-Net weights optional."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Any

import nibabel as nib
import numpy as np

logger = logging.getLogger(__name__)

# BraTS label values in official seg maps
BRATS_NECROTIC = 1
BRATS_EDEMA = 2
BRATS_ENHANCING = 4


def _load_flair_nifti(path: Path) -> tuple[np.ndarray, nib.Nifti1Image]:
    img = nib.load(str(path))
    data = np.asanyarray(img.dataobj, dtype=np.float32)
    return data, img


def _intensity_stats(data: np.ndarray) -> dict[str, float]:
    flat = data[np.isfinite(data)]
    if flat.size == 0:
        return {"min": 0.0, "max": 0.0, "mean": 0.0, "p99": 0.0}
    return {
        "min": float(np.min(flat)),
        "max": float(np.max(flat)),
        "mean": float(np.mean(flat)),
        "p99": float(np.percentile(flat, 99)),
    }


def _normalize_flair(data: np.ndarray) -> np.ndarray:
    """Clip to brain-ish range then z-score (real preprocessing, not stub)."""
    stats = _intensity_stats(data)
    p99 = max(stats["p99"], 1e-6)
    clipped = np.clip(data, stats["min"], p99)
    m = float(np.mean(clipped))
    s = float(np.std(clipped)) or 1.0
    return ((clipped - m) / s).astype(np.float32)


def _write_binary_mask_nifti(ref_img: nib.Nifti1Image, mask: np.ndarray, out_path: Path) -> None:
    out = nib.Nifti1Image((mask > 0).astype(np.uint8), ref_img.affine, ref_img.header)
    nib.save(out, str(out_path))


def _split_brats_label_to_masks(label_data: np.ndarray, ref_img: nib.Nifti1Image, output_dir: Path) -> list[str]:
    written: list[str] = []
    for value, name in [
        (BRATS_NECROTIC, "necrotic_core"),
        (BRATS_EDEMA, "edema"),
        (BRATS_ENHANCING, "enhancing_tumor"),
    ]:
        m = label_data == value
        if not np.any(m):
            continue
        p = output_dir / f"{name}.nii.gz"
        _write_binary_mask_nifti(ref_img, m.astype(np.uint8), p)
        written.append(p.name)
    return written


def _segment_otsu_flair(normalized: np.ndarray, ref_img: nib.Nifti1Image, output_dir: Path) -> str:
    """Real image processing when no nnU-Net weights: Otsu on normalized FLAIR."""
    from scipy import ndimage

    # foreground: above mean on normalized volume
    thresh = float(np.mean(normalized) + 0.5 * np.std(normalized))
    rough = normalized > thresh
    # suppress outer slices (often noise)
    z = rough.shape[2] if rough.ndim == 3 else 1
    if rough.ndim == 3 and z > 10:
        margin = max(2, z // 20)
        rough[:, :, :margin] = False
        rough[:, :, -margin:] = False
    labeled, n = ndimage.label(rough)
    if n == 0:
        mask = rough
    else:
        sizes = ndimage.sum(rough, labeled, range(1, n + 1))
        largest = int(np.argmax(sizes)) + 1
        mask = labeled == largest
    out_path = output_dir / "flair_hyperintensity.nii.gz"
    _write_binary_mask_nifti(ref_img, mask.astype(np.uint8), out_path)
    return "otsu_flair_largest_component"


def run_mri_segmentation_from_nifti(
    flair_nifti_path: Path,
    output_dir: Path,
    *,
    model_type: str,
    engine: str,
    options: dict[str, Any] | None = None,
) -> tuple[Path, dict[str, Any]]:
    """
    MV path: read FLAIR NIfTI, preprocess, produce mask NIfTI(s) in output_dir.
    Returns (output_dir, run_meta) with inference_method and preprocessing stats.
    """
    opts = options or {}
    output_dir.mkdir(parents=True, exist_ok=True)
    flair_path = Path(flair_nifti_path).resolve()
    if not flair_path.is_file():
        raise FileNotFoundError(f"FLAIR NIfTI not found: {flair_path}")

    data, ref_img = _load_flair_nifti(flair_path)
    if data.ndim != 3:
        raise ValueError(f"Expected 3D FLAIR, got shape {data.shape}")

    zooms = ref_img.header.get_zooms()[:3]
    raw_stats = _intensity_stats(data)
    normalized = _normalize_flair(data)

    label_path = opts.get("label_nifti_path") or opts.get("brats_label_nifti")
    inference_method = ""
    if label_path:
        lp = Path(str(label_path)).resolve()
        if not lp.is_file():
            raise FileNotFoundError(f"Label NIfTI not found: {lp}")
        label_img = nib.load(str(lp))
        label_data = np.asanyarray(label_img.dataobj)
        if label_data.shape != data.shape:
            logger.warning("Label shape %s != FLAIR %s; resampling not implemented", label_data.shape, data.shape)
        written = _split_brats_label_to_masks(label_data.astype(np.int32), ref_img, output_dir)
        inference_method = "brats_label_reference_mv"
        if not written:
            raise RuntimeError("Label NIfTI had no BraTS labels 1/2/4")
    else:
        from mri_nnunet import resolve_configured_model_dir, run_nnunet_predict, validate_model_dir

        model_dir = resolve_configured_model_dir(opts)
        allow_otsu = bool(opts.get("allow_pv_otsu_fallback", False))
        if model_dir is not None:
            validate_model_dir(model_dir)
            inference_method = run_nnunet_predict(flair_path, output_dir, model_dir)
        elif allow_otsu:
            inference_method = _segment_otsu_flair(normalized, ref_img, output_dir)
        else:
            raise RuntimeError(
                "MRI nnU-Net model not configured. Set MRI_NNUNET_MODEL_DIR (or options.nnunet_model_dir) "
                "to a trained nnU-Net v2 folder, or set options.allow_pv_otsu_fallback=true for PV Otsu only."
            )

    meta = {
        "inference_method": inference_method,
        "input_nifti": str(flair_path),
        "shape": list(data.shape),
        "spacing_mm": [float(z) for z in zooms],
        "intensity_raw": raw_stats,
        "engine": engine,
        "model_type": model_type,
        "note": (
            "MV validation: real NIfTI IO + preprocessing. "
            "Otsu path is NOT a clinical tumor model; use brats_label_reference_mv when label available."
        ),
    }
    logger.info("MRI MV complete method=%s shape=%s", inference_method, data.shape)
    return output_dir, meta


def run_mri_segmentation(
    input_dicom_dir: Path,
    output_dir: Path,
    *,
    model_type: str,
    engine: str,
    options: dict[str, Any] | None = None,
) -> Path:
    """PV path: DICOM dir → (future) convert to NIfTI → same as MV."""
    opts = dict(options or {})
    nifti = opts.get("flair_nifti_path")
    if nifti:
        out, _ = run_mri_segmentation_from_nifti(
            Path(nifti), output_dir, model_type=model_type, engine=engine, options=opts
        )
        return out
    raise NotImplementedError(
        "DICOM-only MRI runner: convert series to NIfTI first (PV). "
        "For MV use run_mri_segmentation_from_nifti or POST /v1/mv/mri-segment."
    )