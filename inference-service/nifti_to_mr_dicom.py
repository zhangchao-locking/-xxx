"""PV transition: stack NIfTI volume into MR DICOM slices and upload to Orthanc.

Not a clinical acquisition standard — for platform PV validation only.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import nibabel as nib
import numpy as np
import pydicom
from pydicom.dataset import Dataset, FileDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

logger = logging.getLogger(__name__)


def _make_mr_slice(
    pixel_slice: np.ndarray,
    *,
    study_uid: str,
    series_uid: str,
    frame_of_ref: str,
    patient_id: str,
    study_date: str,
    series_number: int,
    instance_number: int,
    slice_location: float,
    series_description: str,
) -> FileDataset:
    rows, cols = pixel_slice.shape
    file_meta = Dataset()
    file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.4"  # MR Image Storage
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

    ds = FileDataset(None, {}, file_meta=file_meta, preamble=b"\0" * 128)
    ds.SOPClassUID = file_meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = study_uid
    ds.SeriesInstanceUID = series_uid
    ds.FrameOfReferenceUID = frame_of_ref
    ds.Modality = "MR"
    ds.PatientID = patient_id
    ds.PatientName = "PV^BraTS^Sample"
    ds.PatientBirthDate = ""
    ds.PatientSex = "O"
    ds.StudyDate = study_date
    ds.StudyTime = "120000"
    ds.StudyID = "PV-MRI-001"
    ds.AccessionNumber = "PVBRATS001"
    ds.SeriesNumber = series_number
    ds.SeriesDescription = series_description
    ds.ProtocolName = series_description
    ds.InstanceNumber = instance_number
    ds.ImagePositionPatient = [0.0, 0.0, float(slice_location)]
    ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
    ds.SliceLocation = float(slice_location)
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.Rows = rows
    ds.Columns = cols
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.PixelRepresentation = 0
    ds.PixelSpacing = [1.0, 1.0]
    ds.SpacingBetweenSlices = 1.0
    ds.SliceThickness = 1.0

    pix = pixel_slice.astype(np.float32)
    pix = np.clip(pix, 0, 4095).astype(np.uint16)
    ds.PixelData = pix.tobytes()
    return ds


def nifti_flair_to_dicom_bytes_list(
    flair_nifti: Path,
    *,
    study_instance_uid: str | None = None,
    series_instance_uid: str | None = None,
    series_description: str = "FLAIR 3D PV BraTS Sample",
) -> tuple[str, str, list[bytes]]:
    """Returns (study_uid, series_uid, list of DICOM file bytes)."""
    img = nib.load(str(flair_nifti))
    data = np.asanyarray(img.dataobj, dtype=np.float32)
    if data.ndim != 3:
        raise ValueError(f"Expected 3D NIfTI, got {data.shape}")

    study_uid = study_instance_uid or generate_uid()
    series_uid = series_instance_uid or generate_uid()
    for_uid = generate_uid()
    study_date = datetime.utcnow().strftime("%Y%m%d")
    patient_id = "PV-BRATS-001"

    out: list[bytes] = []
    n_slices = data.shape[2]
    for z in range(n_slices):
        sl = data[:, :, z]
        ds = _make_mr_slice(
            sl,
            study_uid=study_uid,
            series_uid=series_uid,
            frame_of_ref=for_uid,
            patient_id=patient_id,
            study_date=study_date,
            series_number=401,
            instance_number=z + 1,
            slice_location=float(z),
            series_description=series_description,
        )
        from io import BytesIO

        buf = BytesIO()
        ds.save_as(buf, write_like_original=False)
        out.append(buf.getvalue())
    logger.info("Built %s MR DICOM slices from %s", len(out), flair_nifti)
    return study_uid, series_uid, out


def upload_nifti_flair_study_to_orthanc(
    flair_nifti: Path,
    orthanc_client,
    *,
    study_instance_uid: str | None = None,
    series_instance_uid: str | None = None,
) -> dict[str, Any]:
    study_uid, series_uid, blobs = nifti_flair_to_dicom_bytes_list(
        flair_nifti,
        study_instance_uid=study_instance_uid,
        series_instance_uid=series_instance_uid,
    )
    for raw in blobs:
        orthanc_client.upload_dicom_instance(raw)
    return {
        "study_instance_uid": study_uid,
        "series_instance_uid": series_uid,
        "modality": "MR",
        "instance_count": len(blobs),
        "source_nifti": str(flair_nifti.resolve()),
        "pv_synthetic_dicom": True,
    }