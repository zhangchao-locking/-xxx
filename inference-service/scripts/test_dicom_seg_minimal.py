"""Minimal SEG export smoke (run in WSL venv)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

setattr(np, "bool", np.bool_)
setattr(np, "float", float)
setattr(np, "int", int)
import pydicom
from pydicom.dataset import Dataset, FileDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

# minimal synthetic ref slice
STUDY_UID = generate_uid()
SERIES_UID = generate_uid()
FOR_UID = generate_uid()


def make_ref_slice(rows=64, cols=64, z=0):
    ds = Dataset()
    ds.SOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    ds.SOPInstanceUID = generate_uid()
    ds.StudyInstanceUID = STUDY_UID
    ds.SeriesInstanceUID = SERIES_UID
    ds.FrameOfReferenceUID = FOR_UID
    ds.Modality = "CT"
    ds.Rows = rows
    ds.Columns = cols
    ds.PixelSpacing = [1.0, 1.0]
    ds.SliceThickness = 1.0
    ds.ImagePositionPatient = [0.0, 0.0, float(z)]
    ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
    ds.InstanceNumber = z + 1
    ds.PatientID = "TEST"
    ds.PatientName = "TEST"
    ds.PatientBirthDate = ""
    ds.PatientSex = "O"
    ds.AccessionNumber = ""
    ds.StudyID = "1"
    ds.StudyDate = "20260101"
    ds.StudyTime = "120000"
    ds.ReferringPhysicianName = ""
    return ds

def main():
    from highdicom.content import AlgorithmIdentificationSequence
    from highdicom.seg.content import SegmentDescription
    from highdicom.seg.sop import Segmentation
    from pydicom.sr.coding import Code

    n_slices = 4
    rows, cols = 64, 64
    ref = [make_ref_slice(rows, cols, z) for z in range(n_slices)]
    tissue = Code("T-D0050", "SRT", "Tissue")
    algo = AlgorithmIdentificationSequence(
        name="TotalSegmentator",
        family=Code("123110", "DCM", "Artificial Intelligence"),
        version="2.x",
    )
    seg_desc = [
        SegmentDescription(
            segment_number=1,
            segment_label="liver",
            segmented_property_category=tissue,
            segmented_property_type=tissue,
            algorithm_type="AUTOMATIC",
            algorithm_identification=algo,
        )
    ]
  # BINARY highdicom 0.4: (frames, rows, cols) bool
    pixel = np.zeros((n_slices, rows, cols), dtype=bool)
    pixel[1:3, 20:40, 20:40] = True
    print("pixel shape", pixel.shape, pixel.dtype)
    seg = Segmentation(
        source_images=ref,
        pixel_array=pixel,
        segmentation_type="BINARY",
        segment_descriptions=seg_desc,
        series_instance_uid=generate_uid(),
        series_number=999,
        sop_instance_uid=generate_uid(),
        instance_number=1,
        manufacturer="Test",
        manufacturer_model_name="Test",
        software_versions="1.0",
        device_serial_number="T",
    )
    out = Path("/tmp/test_seg.dcm")
    seg.save_as(out)
    print("OK saved", out.stat().st_size)

if __name__ == "__main__":
    main()