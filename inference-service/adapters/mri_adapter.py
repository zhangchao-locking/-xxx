"""MRI modality adapter — P0 skeleton; P1 nnU-Net runner."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

from registry import RegistryEntry

logger = logging.getLogger(__name__)

_FLAIR_RE = re.compile(r"FLAIR|FL2|T2\s*FLAIR", re.I)
_T1_RE = re.compile(r"T1W?|MPRAGE|BRAVO|SPGR", re.I)
_T2_RE = re.compile(r"T2W?", re.I)
_MR_SKIP_RE = re.compile(
    r"scout|localizer|survey|phoenix|mip|derived|screen\s*save|position",
    re.I,
)


@dataclass
class MriSeriesCandidate:
    orthanc_series_id: str
    series_instance_uid: str
    description: str
    instance_count: int
    sequence_score: int


class MriAdapter:
    def __init__(self, entry: RegistryEntry) -> None:
        self.entry = entry

    def select_series(
        self,
        orthanc,
        study_instance_uid: str,
        series_instance_uid: str | None,
        options: dict[str, Any],
    ) -> tuple[str, str]:
        """
        Returns (orthanc_series_id, series_instance_uid).
        P1: call from orthanc_client MR helpers.
        """
        hint = str(options.get("sequence_hint") or "FLAIR").upper()
        min_slices = int(options.get("min_slices", 20))
        if series_instance_uid:
            sid, _mod = orthanc.resolve_series_orthanc_id(study_instance_uid, series_instance_uid)
            detail = orthanc.get_series(sid)
            suid = detail.get("MainDicomTags", {}).get("SeriesInstanceUID", series_instance_uid)
            return sid, suid

        study_id = orthanc.find_study_orthanc_id(study_instance_uid)
        study = orthanc.get_study(study_id)
        candidates: list[MriSeriesCandidate] = []
        for sid in study.get("Series") or []:
            detail = orthanc.get_series(sid)
            tags = detail.get("MainDicomTags") or {}
            if tags.get("Modality") != "MR":
                continue
            desc = (tags.get("SeriesDescription") or "") + " " + (tags.get("ProtocolName") or "")
            if _MR_SKIP_RE.search(desc):
                continue
            count = len(detail.get("Instances") or [])
            if count < min_slices:
                continue
            score = 0
            if hint == "FLAIR" and _FLAIR_RE.search(desc):
                score = 100
            elif hint == "T1" and _T1_RE.search(desc):
                score = 90
            elif hint == "T2" and _T2_RE.search(desc):
                score = 80
            elif _FLAIR_RE.search(desc):
                score = 50
            candidates.append(
                MriSeriesCandidate(
                    orthanc_series_id=sid,
                    series_instance_uid=tags.get("SeriesInstanceUID", ""),
                    description=desc.strip(),
                    instance_count=count,
                    sequence_score=score,
                )
            )
        if not candidates:
            raise RuntimeError(
                f"No suitable MR series for study {study_instance_uid} (hint={hint}, min_slices={min_slices})"
            )
        candidates.sort(key=lambda c: (c.sequence_score, c.instance_count), reverse=True)
        best = candidates[0]
        logger.info(
            "MRI auto-selected orthanc=%s SeriesInstanceUID=%s score=%s instances=%s desc=%s",
            best.orthanc_series_id,
            best.series_instance_uid,
            best.sequence_score,
            best.instance_count,
            best.description[:80],
        )
        return best.orthanc_series_id, best.series_instance_uid

    def run(
        self,
        orthanc,
        study_instance_uid: str,
        series_instance_uid: str | None,
        model_type: str,
        options: dict[str, Any],
    ) -> dict[str, Any]:
        """PV: Orthanc MR DICOM → NIfTI → MriRunner → platform contract (+ optional SEG)."""
        import shutil
        import tempfile
        from pathlib import Path

        from config import get_settings
        from dicom_stack_to_nifti import dicom_dir_to_nifti
        from mri_result_builder import build_mri_response
        from mri_runner import run_mri_segmentation_from_nifti

        orthanc_sid, resolved_suid = self.select_series(
            orthanc, study_instance_uid, series_instance_uid, options
        )
        temp_dirs: list[Path] = []
        try:
            dicom_dir = Path(tempfile.mkdtemp(prefix="mri_pv_dicom_"))
            out_dir = Path(tempfile.mkdtemp(prefix="mri_pv_out_"))
            temp_dirs.extend([dicom_dir, out_dir])

            orthanc.download_series_dicom_by_orthanc_id(orthanc_sid, output_dir=dicom_dir)
            flair_nii = dicom_dir / "_stacked_flair.nii.gz"
            dicom_dir_to_nifti(dicom_dir, flair_nii)

            run_opts = dict(options)
            if options.get("label_nifti_path"):
                run_opts["label_nifti_path"] = options["label_nifti_path"]
            # PV platform: use nnU-Net when MRI_NNUNET_MODEL_DIR set; else explicit Otsu fallback
            run_opts.setdefault("allow_pv_otsu_fallback", True)

            _, meta = run_mri_segmentation_from_nifti(
                flair_nii,
                out_dir,
                model_type=model_type,
                engine=self.entry.engine,
                options=run_opts,
            )
            method = meta.get("inference_method", "")
            if method == "brats_label_reference_mv":
                source = "brats_label_reference_mv"
            elif method == "nnunet_v2_predict":
                source = "nnunet_mri_brain"
            else:
                source = "mri_pv_otsu_processing"
            result = build_mri_response(
                out_dir,
                study_instance_uid=study_instance_uid,
                series_instance_uid=resolved_suid,
                model_type=model_type,
                source=source,
                engine=self.entry.engine,
                input_nifti_path=str(flair_nii),
                validation_phase="pv_platform",
                inference_method=method,
                extra_metrics={
                    "preprocessing": meta,
                    "pv_orthanc_series_id": orthanc_sid,
                },
            )
            result["metrics"]["source"] = source
            result["metrics"]["dicom_seg_uploaded"] = False

            s = get_settings()
            if s.export_dicom_seg and list(out_dir.glob("*.nii.gz")):
                try:
                    from dicom_seg_export import upload_seg_to_orthanc

                    seg_meta = upload_seg_to_orthanc(
                        out_dir,
                        dicom_dir,
                        orthanc,
                        max_segments=s.dicom_seg_max_segments,
                    )
                    result.setdefault("mask", {})
                    if isinstance(result["mask"], dict):
                        result["mask"]["dicom_seg"] = seg_meta
                        result["mask"]["format"] = "mri_nifti_v1+dicom_seg"
                    result["metrics"]["dicom_seg_uploaded"] = True
                    hints = result.get("display_hints") or {}
                    if isinstance(hints, dict):
                        hints["seg_series_uid"] = seg_meta.get("series_instance_uid")
                        hints["dicom_seg_available"] = True
                        hints["validation_phase"] = "pv_platform"
                        result["display_hints"] = hints
                except Exception as seg_exc:
                    logger.warning("MRI DICOM SEG export skipped: %s", seg_exc)
                    result["metrics"]["dicom_seg_error"] = str(seg_exc)[:300]

            hints = result.get("display_hints") or {}
            if isinstance(hints, dict):
                hints.setdefault("validation_phase", "pv_platform")
                hints["hud_recommended"] = True
                hints["viewer_note"] = (
                    "PV：平台任务已完成；OHIF 打开本 Study 后选择 MR 源序列与 SEG（若有）。"
                )
                result["display_hints"] = hints
            return result
        finally:
            for d in temp_dirs:
                shutil.rmtree(d, ignore_errors=True)