"""Stack downloaded MR DICOM slices to single NIfTI (PV)."""

from __future__ import annotations

from pathlib import Path

import nibabel as nib
import numpy as np
import pydicom


def dicom_dir_to_nifti(dicom_dir: Path, out_path: Path) -> Path:
    files = sorted(dicom_dir.glob("*.dcm"))
    if not files:
        raise RuntimeError(f"No DICOM in {dicom_dir}")
    slices: list[tuple[float, np.ndarray]] = []
    for f in files:
        ds = pydicom.dcmread(str(f), force=True)
        if not getattr(ds, "PixelData", None):
            continue
        arr = ds.pixel_array.astype(np.float32)
        z = float(getattr(ds, "SliceLocation", getattr(ds, "InstanceNumber", 0)))
        slices.append((z, arr))
    slices.sort(key=lambda x: x[0])
    vol = np.stack([s[1] for s in slices], axis=2)
    ref = pydicom.dcmread(str(files[0]), force=True)
    spacing = [
        float(getattr(ref, "PixelSpacing", [1.0, 1.0])[0]),
        float(getattr(ref, "PixelSpacing", [1.0, 1.0])[1]),
        float(getattr(ref, "SpacingBetweenSlices", 1.0) or 1.0),
    ]
    affine = np.diag([spacing[0], spacing[1], spacing[2], 1.0])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    nib.save(nib.Nifti1Image(vol, affine), str(out_path))
    return out_path