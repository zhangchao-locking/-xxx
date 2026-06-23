"""CT modality — TotalSegmentator path (unchanged behavior from main._run_real_segment)."""

from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

from config import get_settings
from orthanc_client import OrthancClient
from result_parser import parse_segmentation_results
from segmentator import get_runner

from display_hints import attach_display_hints

logger = logging.getLogger(__name__)


def run_ct_segment(
    orthanc: OrthancClient,
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None,
) -> dict:
    _ = options
    runner = get_runner()
    temp_dirs: list[Path] = []
    try:
        input_dir = Path(tempfile.mkdtemp(prefix="seg_input_"))
        output_dir = Path(tempfile.mkdtemp(prefix="seg_output_"))
        temp_dirs.extend([input_dir, output_dir])

        orthanc.download_series_dicom(
            study_instance_uid,
            series_instance_uid,
            output_dir=input_dir,
        )
        seg_output = runner.run(input_dir, output_dir)
        result = parse_segmentation_results(
            seg_output,
            study_instance_uid,
            series_instance_uid,
            model_type=model_type,
        )
        s = get_settings()
        if s.export_dicom_seg:
            try:
                from dicom_seg_export import upload_seg_to_orthanc

                seg_meta = upload_seg_to_orthanc(
                    seg_output,
                    input_dir,
                    orthanc,
                    max_segments=s.dicom_seg_max_segments,
                )
                result.setdefault("mask", {})
                if isinstance(result["mask"], dict):
                    result["mask"]["dicom_seg"] = seg_meta
                    result["mask"]["format"] = "totalsegmentator_v1+dicom_seg"
                result["metrics"]["dicom_seg_uploaded"] = True
                logger.info(
                    "DICOM SEG uploaded to Orthanc: %s",
                    seg_meta.get("series_instance_uid"),
                )
            except Exception as seg_exc:
                logger.warning("DICOM SEG export skipped: %s", seg_exc)
                result["metrics"]["dicom_seg_uploaded"] = False
                result["metrics"]["dicom_seg_error"] = str(seg_exc)[:300]
        result["metrics"]["modality"] = "CT"
        attach_display_hints(result, study_instance_uid, series_instance_uid)
        return result
    finally:
        for d in temp_dirs:
            shutil.rmtree(d, ignore_errors=True)