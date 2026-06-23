"""Modality adapters — CT delegates to existing segment path; MRI P0 skeleton."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from registry import RegistryEntry, resolve

if TYPE_CHECKING:
    from orthanc_client import OrthancClient

    class SegmentRequestLike:
        study_instance_uid: str
        series_instance_uid: str | None
        model_type: str
        options: dict[str, Any] | None


def run_registered_segment(
    entry: RegistryEntry,
    orthanc: "OrthancClient",
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None,
) -> dict[str, Any]:
    if model_type in ("brain_lesion_demo",):
        from adapters.brain_lesion_adapter import run_brain_lesion_segment

        return run_brain_lesion_segment(
            entry,
            orthanc,
            study_instance_uid,
            series_instance_uid,
            model_type,
            options,
        )
    if entry.engine == "demo":
        from adapters.demo_adapter import run_demo_segment
        from registry import raw_row

        return run_demo_segment(
            entry,
            orthanc,
            study_instance_uid,
            series_instance_uid,
            model_type,
            options,
            registry_row=raw_row(model_type),
        )
    if entry.adapter == "us" or entry.engine == "us_tn3k":
        from adapters.us_adapter import UsAdapter

        return UsAdapter(entry).run(
            orthanc, study_instance_uid, series_instance_uid, model_type, options or {}
        )
    if entry.adapter == "mri":
        from adapters.mri_adapter import MriAdapter

        return MriAdapter(entry).run(
            orthanc, study_instance_uid, series_instance_uid, model_type, options or {}
        )
    from adapters.ct_adapter import run_ct_segment

    return run_ct_segment(
        orthanc, study_instance_uid, series_instance_uid, model_type, options
    )


def dispatch_by_model_type(
    orthanc: "OrthancClient",
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None,
) -> dict[str, Any]:
    entry = resolve(model_type)
    if entry is None:
        if model_type.startswith("mri_"):
            raise ValueError(
                f"MRI model_type '{model_type}' not in algorithm_registry.yaml "
                "(install PyYAML and ensure config/algorithm_registry.yaml exists)"
            )
        from adapters.ct_adapter import run_ct_segment

        return run_ct_segment(
            orthanc, study_instance_uid, series_instance_uid, model_type, options
        )
    return run_registered_segment(
        entry, orthanc, study_instance_uid, series_instance_uid, model_type, options
    )