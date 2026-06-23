"""US modality — TN3K thyroid 2D (native JPG/PNG or legacy Orthanc DICOM)."""

from __future__ import annotations

import logging
from typing import Any

from registry import RegistryEntry

logger = logging.getLogger(__name__)


class UsAdapter:
    def __init__(self, entry: RegistryEntry) -> None:
        self.entry = entry

    def run(
        self,
        orthanc,
        study_instance_uid: str,
        series_instance_uid: str | None,
        model_type: str,
        options: dict[str, Any],
    ) -> dict[str, Any]:
        if not model_type.startswith("us_thyroid_tn3k"):
            raise NotImplementedError(
                f"US model_type={model_type} not supported (use us_thyroid_tn3k_nnunet / _mkunet)"
            )
        from us_tn3k.us_tn3k_runner import run_on_image

        opts = dict(options or {})
        input_mode = opts.get("input_mode") or getattr(self.entry, "input_mode", "")
        use_native = input_mode == "us_native_image" or bool(opts.get("native_image_url"))

        if use_native:
            from us_tn3k.native_us_fetch import fetch_us_frame_from_native

            image, suid, seruid = fetch_us_frame_from_native(
                study_instance_uid, series_instance_uid, opts
            )
        else:
            from us_tn3k.orthanc_us_fetch import fetch_us_frame_pil

            logger.warning(
                "US inference via Orthanc DICOM is deprecated; prefer us_native_image"
            )
            image, suid, seruid = fetch_us_frame_pil(orthanc, study_instance_uid, series_instance_uid)

        opts.setdefault("study_instance_uid", suid)
        opts.setdefault("series_instance_uid", seruid)
        out = run_on_image(image, model_type, opts)
        out["metrics"]["study_instance_uid"] = suid
        out["metrics"]["series_instance_uid"] = seruid
        out["metrics"]["input_mode"] = "us_native_image" if use_native else "dicom_us_2d"
        if use_native and out.get("display_hints"):
            out["display_hints"]["overlay_mode"] = "workbench_2d_native"
            out["display_hints"]["message"] = (
                "2D US native image — view in workbench US viewer; contours in annotation payload."
            )
        return out
