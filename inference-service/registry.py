"""Load algorithm_registry.yaml — map model_type to modality / adapter / engine."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_REGISTRY_PATH = Path(__file__).resolve().parent / "config" / "algorithm_registry.yaml"


@dataclass(frozen=True)
class RegistryEntry:
    model_type: str
    modality: str
    engine: str
    adapter: str
    enabled: bool
    description: str = ""
    body_part: str = ""
    task_type: str = "segmentation"
    labels: tuple[str, ...] = ()
    model_dir: str = ""
    supports_dicom_seg: bool = False


def _load_raw() -> list[dict[str, Any]]:
    if not _REGISTRY_PATH.is_file():
        return []
    data = yaml.safe_load(_REGISTRY_PATH.read_text(encoding="utf-8")) or {}
    return list(data.get("algorithms") or [])


def raw_row(model_type: str) -> dict[str, Any] | None:
    for row in _load_raw():
        if str(row.get("model_type")) == model_type:
            return row
    return None


@lru_cache
def all_entries() -> tuple[RegistryEntry, ...]:
    out: list[RegistryEntry] = []
    for row in _load_raw():
        labels = row.get("labels") or []
        if isinstance(labels, str):
            labels = [labels]
        out.append(
            RegistryEntry(
                model_type=str(row["model_type"]),
                modality=str(row.get("modality", "CT")),
                engine=str(row.get("engine", "")),
                adapter=str(row.get("adapter", "ct")),
                enabled=bool(row.get("enabled", True)),
                description=str(row.get("description", "")),
                body_part=str(row.get("body_part", "")),
                task_type=str(row.get("task_type", "segmentation")),
                labels=tuple(str(x) for x in labels),
                model_dir=str(row.get("model_dir", "")),
                supports_dicom_seg=bool(row.get("supports_dicom_seg", False)),
            )
        )
    return tuple(out)


def resolve(model_type: str) -> RegistryEntry | None:
    for e in all_entries():
        if e.model_type == model_type and e.enabled:
            return e
    return None


def is_ct_model(model_type: str) -> bool:
    """True if registered as CT or legacy unknown (defaults to CT path)."""
    e = resolve(model_type)
    if e is None:
        return True
    return e.modality.upper() in ("CT", "CTA")