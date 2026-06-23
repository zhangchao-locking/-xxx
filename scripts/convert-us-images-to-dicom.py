#!/usr/bin/env python3
"""
Convert TN3K PNG/JPG ultrasound samples to synthetic US DICOM for Orthanc/OHIF.

DISCLAIMER: Demo / synthetic patient metadata — NOT real clinical data.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

try:
    import numpy as np
    import pydicom
    from pydicom.dataset import Dataset, FileDataset
    from pydicom.uid import ExplicitVRLittleEndian, generate_uid
    from PIL import Image
except ImportError as e:
    print("Install: pip install pydicom pillow numpy", e)
    sys.exit(1)

DEMO = {
    "PatientName": "US Demo 001",
    "PatientID": "US-DEMO-001",
    "PatientSex": "O",
    "StudyDescription": "Thyroid Ultrasound Demo",
    "SeriesDescription": "TN3K JPG Converted US",
    "InstitutionName": "MedImg Platform Synthetic",
}


def image_to_dicom(img_path: Path, out_path: Path, study_uid: str, series_uid: str, instance_number: int) -> str:
    img = Image.open(img_path).convert("L")
    arr = np.array(img, dtype=np.uint8)

    meta = Dataset()
    meta.MediaStorageSOPClassUID = pydicom.uid.SecondaryCaptureImageStorage
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian

    ds = FileDataset(str(out_path), {}, file_meta=meta, preamble=b"\0" * 128)
    ds.is_little_endian = True
    ds.is_implicit_VR = False

    now = datetime.now()
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = study_uid
    ds.SeriesInstanceUID = series_uid
    ds.Modality = "US"
    ds.PatientName = DEMO["PatientName"]
    ds.PatientID = DEMO["PatientID"]
    ds.PatientSex = DEMO["PatientSex"]
    ds.StudyDate = now.strftime("%Y%m%d")
    ds.StudyTime = now.strftime("%H%M%S")
    ds.StudyDescription = DEMO["StudyDescription"]
    ds.SeriesDescription = DEMO["SeriesDescription"]
    ds.SeriesNumber = 1
    ds.InstanceNumber = instance_number
    ds.ContentDate = ds.StudyDate
    ds.ContentTime = ds.StudyTime
    ds.ImageType = ["DERIVED", "SECONDARY", "SYNTHETIC"]
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.Rows, ds.Columns = arr.shape
    ds.BitsAllocated = 8
    ds.BitsStored = 8
    ds.HighBit = 7
    ds.PixelRepresentation = 0
    ds.PixelData = arr.tobytes()
    ds.RescaleIntercept = "0"
    ds.RescaleSlope = "1"
    ds.Manufacturer = "MedImgSynthetic"
    ds.SeriesDescription = f"{DEMO['SeriesDescription']} — {img_path.name}"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    ds.save_as(str(out_path), write_like_original=False)
    return ds.StudyInstanceUID


def main() -> int:
    p = argparse.ArgumentParser(description="PNG/JPG -> synthetic US DICOM (demo metadata)")
    p.add_argument("input", nargs="+", help="Image files or directories")
    p.add_argument("-o", "--output", default="data/synthetic-us-dicom", help="Output directory")
    p.add_argument("--study-uid", default="", help="Reuse StudyInstanceUID (optional)")
    args = p.parse_args()

    paths: list[Path] = []
    for item in args.input:
        ip = Path(item)
        if ip.is_dir():
            paths.extend(sorted(ip.glob("*.png")) + sorted(ip.glob("*.jpg")) + sorted(ip.glob("*.jpeg")))
        elif ip.is_file():
            paths.append(ip)
    if not paths:
        print("No images found")
        return 2

    study_uid = args.study_uid or generate_uid()
    series_uid = generate_uid()
    out_dir = Path(args.output)
    print("Synthetic demo patient:", DEMO["PatientName"], DEMO["PatientID"])
    print("StudyInstanceUID:", study_uid)

    for i, img_path in enumerate(paths, 1):
        out = out_dir / f"{img_path.stem}_US_{i:04d}.dcm"
        image_to_dicom(img_path, out, study_uid, series_uid, i)
        print("wrote", out)

    manifest = out_dir / "manifest.txt"
    manifest.write_text(
        f"study_uid={study_uid}\nseries_uid={series_uid}\ncount={len(paths)}\n"
        "import: curl -X POST http://127.0.0.1:8042/instances --data-binary @file.dcm\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())