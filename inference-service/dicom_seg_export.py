"""Export TotalSegmentator NIfTI masks to DICOM SEG (highdicom) for OHIF."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import nibabel as nib
import numpy as np
import pydicom
from pydicom.sr.coding import Code
from pydicom.uid import generate_uid

logger = logging.getLogger(__name__)

# highdicom 0.4.0 uses removed NumPy aliases (must run before `import highdicom`).
if not hasattr(np, "bool"):
    np.bool = np.bool_  # type: ignore[attr-defined]
elif np.bool is bool:  # NumPy 1.24+ may expose builtin; highdicom checks `dtype is np.bool`
    np.bool = np.bool_  # type: ignore[attr-defined]
if not hasattr(np, "float"):
    np.float = float  # type: ignore[attr-defined]
if not hasattr(np, "int"):
    np.int = int  # type: ignore[attr-defined]


def _sanitize_da(value: object) -> str | None:
    """DICOM DA must be YYYYMMDD; anonymized studies often use placeholders."""
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.upper() in ("ANONYMOUS", "UNKNOWN", "NA", "N/A"):
        return ""
    if len(s) == 8 and s.isdigit():
        return s
    return ""


def _sanitize_reference_dataset(ds: pydicom.Dataset) -> pydicom.Dataset:
    """Fix tags that break highdicom copy (invalid DA, etc.)."""
    if hasattr(ds, "PatientBirthDate"):
        ds.PatientBirthDate = _sanitize_da(ds.PatientBirthDate) or ""
    if hasattr(ds, "StudyDate"):
        fixed = _sanitize_da(ds.StudyDate)
        if fixed is not None and fixed != "":
            ds.StudyDate = fixed
        elif str(getattr(ds, "StudyDate", "")).upper() in ("ANONYMOUS", "UNKNOWN"):
            ds.StudyDate = ""
    return ds


def _load_reference_series(dicom_dir: Path) -> list[pydicom.Dataset]:
    files = sorted(dicom_dir.glob("*.dcm"))
    if not files:
        raise RuntimeError(f"No DICOM in {dicom_dir}")
    slices: list[pydicom.Dataset] = []
    for f in files:
        ds = pydicom.dcmread(str(f), force=True)
        if getattr(ds, "Rows", None) and getattr(ds, "Columns", None):
            slices.append(_sanitize_reference_dataset(ds))
    if not slices:
        raise RuntimeError("No valid slices for SEG reference")

    def sort_key(ds: pydicom.Dataset) -> float:
        ipp = getattr(ds, "ImagePositionPatient", None)
        if ipp and len(ipp) >= 3:
            return float(ipp[2])
        return float(getattr(ds, "InstanceNumber", 0))

    slices.sort(key=sort_key)
    return slices


def _resample_mask(mask_data: np.ndarray, ref_shape: tuple[int, int, int]) -> np.ndarray:
    if mask_data.shape == ref_shape:
        return (mask_data > 0).astype(np.uint8)
    try:
        from scipy.ndimage import zoom

        factors = [ref_shape[i] / mask_data.shape[i] for i in range(3)]
        out = zoom(mask_data.astype(np.float32), factors, order=0)
        return (out > 0.5).astype(np.uint8)
    except ImportError:
        logger.warning("scipy not installed; skipping resample (shape mismatch may fail SEG)")
        return (mask_data > 0).astype(np.uint8)


def upload_seg_to_orthanc(
    seg_output_dir: Path,
    reference_dicom_dir: Path,
    orthanc_client,
    max_segments: int = 12,
) -> dict:
    """Build SEG, upload to Orthanc; return metadata for platform mask."""
    raw, n_labels = export_seg_to_bytes_with_count(
        seg_output_dir, reference_dicom_dir, max_segments=max_segments
    )
    meta = orthanc_client.upload_dicom_instance(raw)
    from io import BytesIO

    ds = pydicom.dcmread(BytesIO(raw), force=True)
    return {
        "uploaded": True,
        "orthanc_instance_id": meta.get("ID"),
        "series_instance_uid": str(getattr(ds, "SeriesInstanceUID", "")),
        "sop_instance_uid": str(getattr(ds, "SOPInstanceUID", "")),
        "modality": "SEG",
        "segment_count_exported": n_labels,
    }


def export_seg_to_bytes_with_count(
    seg_output_dir: Path,
    reference_dicom_dir: Path,
    max_segments: int = 12,
    min_voxels: int = 500,
) -> tuple[bytes, int]:
    """Returns (dicom_bytes, number_of_segment_labels)."""
    from highdicom.content import AlgorithmIdentificationSequence
    from highdicom.seg.content import SegmentDescription
    from highdicom.seg.sop import Segmentation

    ref_slices = _load_reference_series(reference_dicom_dir)
    rows, cols = int(ref_slices[0].Rows), int(ref_slices[0].Columns)
    n_slices = len(ref_slices)
    ref_shape = (rows, cols, n_slices)

    label_map = np.zeros(ref_shape, dtype=np.uint8)
    segment_descriptions: list[SegmentDescription] = []
    seg_idx = 0
    tissue_code = Code("T-D0050", "SRT", "Tissue")
    algorithm_identification = AlgorithmIdentificationSequence(
        name="TotalSegmentator",
        family=Code("123110", "DCM", "Artificial Intelligence"),
        version="2.x",
    )

    candidates: list[tuple[int, Path, str]] = []
    for p in sorted(seg_output_dir.glob("*.nii.gz")):
        label = p.stem.replace(".nii", "")
        data = nib.load(str(p)).get_fdata()
        vox = int(np.count_nonzero(data))
        if vox >= min_voxels:
            candidates.append((vox, p, label))
    candidates.sort(reverse=True, key=lambda x: x[0])
    candidates = candidates[:max_segments]

    for _vox, path, label in candidates:
        data = nib.load(str(path)).get_fdata()
        mask = _resample_mask(data, ref_shape)
        if not np.any(mask):
            continue
        seg_idx += 1
        label_map[mask > 0] = np.uint8(seg_idx)
        segment_descriptions.append(
            SegmentDescription(
                segment_number=int(seg_idx),
                segment_label=label[:64],
                segmented_property_category=tissue_code,
                segmented_property_type=tissue_code,
                algorithm_type="AUTOMATIC",
                algorithm_identification=algorithm_identification,
            )
        )

    if seg_idx == 0:
        raise RuntimeError("No segments for DICOM SEG export")

    frames = np.zeros((n_slices, rows, cols), dtype=np.uint8)
    for z in range(n_slices):
        frames[z, :, :] = label_map[:, :, z]

    seg = Segmentation(
        source_images=ref_slices,
        pixel_array=frames,
        segmentation_type="BINARY",
        segment_descriptions=segment_descriptions,
        series_instance_uid=generate_uid(),
        series_number=int(999),
        sop_instance_uid=generate_uid(),
        instance_number=int(1),
        manufacturer="MedImg Platform",
        manufacturer_model_name="TotalSegmentator SEG",
        software_versions="1.0",
        device_serial_number="MIP",
    )
    with tempfile.NamedTemporaryFile(suffix=".dcm", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        seg.save_as(tmp_path)
        return tmp_path.read_bytes(), seg_idx
    finally:
        tmp_path.unlink(missing_ok=True)


def export_seg_to_bytes(
    seg_output_dir: Path,
    reference_dicom_dir: Path,
    max_segments: int = 12,
    min_voxels: int = 500,
) -> bytes:
    raw, _ = export_seg_to_bytes_with_count(
        seg_output_dir, reference_dicom_dir, max_segments, min_voxels
    )
    return raw
