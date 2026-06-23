"""Generate minimal BraTS-like FLAIR + seg NIfTI for MV smoke (not clinical data)."""

from __future__ import annotations

import sys
from pathlib import Path

import nibabel as nib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "testdata" / "brats_mv_sample"


def main() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    shape = (128, 128, 64)
    affine = np.diag([1.0, 1.0, 1.0, 1.0])
    flair = np.random.randn(*shape).astype(np.float32) * 50 + 100
    # synthetic hyperintense region
    flair[48:80, 48:80, 20:45] += 200

    seg = np.zeros(shape, dtype=np.int16)
    seg[55:70, 55:70, 25:35] = 1  # necrotic
    seg[50:75, 50:75, 22:40] = 2  # edema (overwrites some)
    seg[58:68, 58:68, 28:32] = 4  # enhancing

    flair_path = SAMPLE_DIR / "BraTS-MV-SAMPLE-flair.nii.gz"
    seg_path = SAMPLE_DIR / "BraTS-MV-SAMPLE-seg.nii.gz"
    nib.save(nib.Nifti1Image(flair, affine), str(flair_path))
    nib.save(nib.Nifti1Image(seg, affine), str(seg_path))
    print(f"Wrote {flair_path}")
    print(f"Wrote {seg_path}")


if __name__ == "__main__":
    main()