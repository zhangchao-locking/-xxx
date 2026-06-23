"""Brain lesion model — real runner slot + demo fallback (onboarding)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from registry import RegistryEntry, raw_row

if TYPE_CHECKING:
    from orthanc_client import OrthancClient

BRAIN_LESION_MODEL_TYPES = frozenset({"brain_lesion_demo"})


def resolve_model_dir(entry: RegistryEntry, raw: dict[str, Any] | None) -> tuple[Path | None, str]:
    """Registry model_dir or BRAIN_LESION_MODEL_DIR env."""
    raw = raw or {}
    explicit = (raw.get("model_dir") or entry.model_dir or "").strip()
    env = (os.environ.get("BRAIN_LESION_MODEL_DIR") or "").strip()
    for candidate in (explicit, env):
        if not candidate:
            continue
        p = Path(candidate)
        if p.is_dir():
            return p, str(p)
    return None, explicit or env or ""


def weights_ready(model_dir: Path | None) -> bool:
    if model_dir is None:
        return False
    # nnU-Net style: dataset.json or plans.pkl; generic: weights.pt / model.onnx
    markers = (
        "dataset.json",
        "plans.pkl",
        "checkpoint_final.pth",
        "model.onnx",
        "weights.pt",
    )
    return any((model_dir / m).is_file() for m in markers)


def run_brain_lesion_real(
    entry: RegistryEntry,
    orthanc: "OrthancClient",
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None,
    *,
    model_dir: Path,
    registry_row: dict[str, Any] | None,
) -> dict[str, Any]:
    """
    Real inference entry — implement nnU-Net / custom torch here when weights exist.
    Raises if weights dir exists but inference code not wired (explicit vs silent demo).
    """
    raw = registry_row or raw_row(model_type) or {}
    labels = list(raw.get("labels") or entry.labels or ["brain_lesion"])
    raise NotImplementedError(
        f"brain_lesion real runner: weights found at {model_dir} but inference pipeline "
        "is not wired yet. Implement run_brain_lesion_real() (e.g. nnU-Net predict) "
        "or remove weights to use demo fallback. See docs/brain-lesion-model-upgrade.md"
    )


def run_brain_lesion_segment(
    entry: RegistryEntry,
    orthanc: "OrthancClient",
    study_instance_uid: str,
    series_instance_uid: str | None,
    model_type: str,
    options: dict[str, Any] | None,
) -> dict[str, Any]:
    """
    Dispatch: real runner when weights ready; else demo fallback (platform chain intact).
    """
    raw = raw_row(model_type)
    model_dir_path, model_dir_str = resolve_model_dir(entry, raw)
    opts = options or {}
    allow_demo = opts.get("allow_demo_fallback", True)
    if opts.get("require_real_weights"):
        allow_demo = False

    if weights_ready(model_dir_path):
        return run_brain_lesion_real(
            entry,
            orthanc,
            study_instance_uid,
            series_instance_uid,
            model_type,
            options,
            model_dir=model_dir_path,  # type: ignore[arg-type]
            registry_row=raw,
        )

    if not allow_demo:
        raise FileNotFoundError(
            f"brain_lesion model not ready: set model_dir in registry or "
            f"BRAIN_LESION_MODEL_DIR to a directory containing weights "
            f"(dataset.json / checkpoint_final.pth / model.onnx). Got: {model_dir_str or '(empty)'}"
        )

    from adapters.demo_adapter import run_demo_segment

    out = run_demo_segment(
        entry,
        orthanc,
        study_instance_uid,
        series_instance_uid,
        model_type,
        options,
        registry_row=raw,
    )
    m = out.setdefault("metrics", {})
    m["runner_mode"] = "demo_fallback"
    m["real_runner_slot"] = "adapters.brain_lesion_adapter.run_brain_lesion_real"
    m["model_dir_configured"] = bool(model_dir_str)
    m["model_dir_exists"] = model_dir_path is not None
    m["onboarding_note"] = (
        "当前为 demo_fallback：配置有效 model_dir 后将走 run_brain_lesion_real。"
        "见 docs/brain-lesion-model-upgrade.md"
    )
    return out