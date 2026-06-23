import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.mri_adapter import MriAdapter
from orthanc_client import OrthancClient
from registry import resolve

study = sys.argv[1]
series = sys.argv[2]
e = resolve("mri_brain_flair_3d")
print("entry", e)
r = MriAdapter(e).run(
    OrthancClient(),
    study,
    series,
    "mri_brain_flair_3d",
    {"min_slices": 3},
)
m = r["metrics"]
print("OK modality=", m.get("modality"), "source=", m.get("source"), "phase=", m.get("validation_phase"), "seg=", m.get("dicom_seg_uploaded"))