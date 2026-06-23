"""Register external PNG+mask segmentation benchmarks into research datasets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.research_auth import ResearchPrincipal
from app.models.research_dataset import ResearchDataset
from app.models.research_dataset_member import ResearchDatasetMember
from app.services import research_anonymization


def _project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    path = manifest_path.resolve()
    if not path.is_file():
        raise FileNotFoundError(f"manifest not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def register_png_benchmark_from_manifest(
    db: Session,
    principal: ResearchPrincipal,
    manifest_path: Path,
    *,
    dataset_name: str | None = None,
    reuse_code: str | None = None,
) -> tuple[ResearchDataset, int]:
    manifest = load_manifest(manifest_path)
    samples = manifest.get("samples") or []
    if not samples:
        raise ValueError("manifest has no samples")

    name = dataset_name or manifest.get("dataset_name") or "PNG Segmentation Benchmark"
    benchmark_root = manifest_path.parent.resolve()

    if reuse_code:
        ds = db.scalars(select(ResearchDataset).where(ResearchDataset.code == reuse_code)).first()
        if not ds:
            raise ValueError(f"dataset code not found: {reuse_code}")
    else:
        code_hint = manifest.get("dataset_code_hint")
        existing = None
        if code_hint:
            existing = db.scalars(select(ResearchDataset).where(ResearchDataset.code == code_hint)).first()
        if existing:
            ds = existing
        else:
            code = code_hint or f"BENCH-PNG-{manifest_path.parent.name.upper()[:12]}"
            ds = ResearchDataset(
                code=code,
                name=name,
                description=manifest.get("description"),
                source="external_png_segmentation",
                filter_criteria_json=json.dumps(
                    {
                        "task_type": manifest.get("task_type", "segmentation"),
                        "modality": manifest.get("modality", "PNG-2D"),
                        "manifest_path": str(manifest_path.relative_to(_project_root())).replace("\\", "/")
                        if manifest_path.is_relative_to(_project_root())
                        else str(manifest_path),
                        "benchmark_root": str(benchmark_root),
                        "schema": manifest.get("schema"),
                    },
                    ensure_ascii=False,
                ),
                created_by_user_id=principal.user_id,
                status="draft",
                anonymization_policy="external_deidentified",
            )
            db.add(ds)
            db.flush()

    added = 0
    for sample in samples:
        uid = sample.get("study_instance_uid") or f"PNG-SEG.{sample.get('sample_id')}"
        exists = db.scalars(
            select(ResearchDatasetMember).where(
                ResearchDatasetMember.dataset_id == ds.id,
                ResearchDatasetMember.study_instance_uid == uid,
            )
        ).first()
        if exists:
            continue

        img_rel = sample.get("image_path", "")
        msk_rel = sample.get("mask_path", "")
        img_abs = (_project_root() / img_rel).resolve() if img_rel else None
        msk_abs = (_project_root() / msk_rel).resolve() if msk_rel else None

        quant = {
            "image_width": (sample.get("image_size") or [None, None])[0],
            "image_height": (sample.get("image_size") or [None, None])[1],
            "mask_is_binary": int(bool(sample.get("is_binary"))),
            "has_mask": int(bool(sample.get("has_mask", True))),
        }
        anon_payload = research_anonymization.build_member_anonymized_payload(
            uid,
            None,
            [],
            [],
            modality=manifest.get("modality", "PNG-2D"),
            platform_proxies={
                "modality_group": "PNG",
                "has_ai_segmentation": 0,
                "task_type": manifest.get("task_type", "segmentation"),
            },
            label_status="available" if sample.get("has_mask") else "unavailable",
            outcome_label=None,
        )
        anon_payload["quantification_metrics"] = [quant]

        provenance = {
            "source_type": sample.get("source_type", "external_png_segmentation"),
            "label_type": sample.get("label_type", "binary_mask"),
            "task_type": manifest.get("task_type", "segmentation"),
            "sample_id": sample.get("sample_id"),
            "image_path": img_rel,
            "mask_path": msk_rel,
            "image_abs": str(img_abs) if img_abs else None,
            "mask_abs": str(msk_abs) if msk_abs else None,
            "source_image_id": sample.get("source_image_id"),
            "cohort": sample.get("cohort", "positive"),
            "benchmark_manifest": str(manifest_path),
        }

        member = ResearchDatasetMember(
            dataset_id=ds.id,
            study_instance_uid=uid,
            patient_id_snapshot=None,
            annotation_version_ids_json="[]",
            ai_result_ids_json="[]",
            report_id=None,
            anonymized_payload_json=research_anonymization.dumps_payload(anon_payload),
            provenance_json=json.dumps(provenance, ensure_ascii=False),
        )
        db.add(member)
        added += 1

    if added:
        ds.version_number += 1
        ds.status = "active"
    db.commit()
    db.refresh(ds)
    return ds, added


def get_benchmark_manifest_for_dataset(db: Session, dataset_id: int) -> dict | None:
    ds = db.get(ResearchDataset, dataset_id)
    if not ds or not ds.filter_criteria_json:
        return None
    criteria = json.loads(ds.filter_criteria_json)
    rel = criteria.get("manifest_path")
    if not rel:
        return None
    path = _project_root() / rel
    if path.is_file():
        return load_manifest(path)
    return None
