"""Export research datasets into Camyla-consumable input directories."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.services.dataset_export_service import export_dataset_manifest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CAMYLA_JOBS_ROOT = PROJECT_ROOT / "data" / "camyla_jobs"


def _load_platform_context(dataset_id: int) -> dict:
    """Attach optional benchmark eval / feature summaries for Camyla manifest."""
    ctx: dict = {}
    eval_path = PROJECT_ROOT / "data" / "benchmarks" / "pancreas_png_mini" / "eval_predictions_real.json"
    if dataset_id == 5 and eval_path.is_file():
        try:
            eval_data = json.loads(eval_path.read_text(encoding="utf-8"))
            ctx["segmentation_eval_summary"] = {
                "source": str(eval_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "aggregate": eval_data.get("aggregate"),
                "summary": eval_data.get("summary"),
            }
        except Exception:
            pass
    return ctx


def export_camyla_input(db: Session, dataset_id: int, job_id: str) -> dict:
    """Materialize dataset under data/camyla_jobs/<job_id>/input and return export metadata."""
    manifest = export_dataset_manifest(db, dataset_id)
    input_root = CAMYLA_JOBS_ROOT / job_id / "input"
    images_dir = input_root / "images"
    masks_dir = input_root / "masks"
    images_dir.mkdir(parents=True, exist_ok=True)
    masks_dir.mkdir(parents=True, exist_ok=True)

    exported_samples: list[dict] = []
    for member in manifest.get("members") or []:
        sample_id = member.get("sample_id")
        image_rel = member.get("image_path")
        mask_rel = member.get("mask_path")
        if not sample_id or not image_rel:
            continue
        src_img = (PROJECT_ROOT / str(image_rel)).resolve()
        if not src_img.is_file():
            continue
        dst_img = images_dir / f"{sample_id}.png"
        shutil.copy2(src_img, dst_img)
        dst_mask = None
        if mask_rel:
            src_mask = (PROJECT_ROOT / str(mask_rel)).resolve()
            if src_mask.is_file():
                dst_mask = masks_dir / f"{sample_id}.png"
                shutil.copy2(src_mask, dst_mask)
        exported_samples.append(
            {
                "sample_id": sample_id,
                "study_instance_uid": member.get("study_instance_uid"),
                "image_path": str(dst_img.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                "mask_path": str(dst_mask.relative_to(PROJECT_ROOT)).replace("\\", "/") if dst_mask else None,
                "source_image_path": image_rel,
                "source_mask_path": mask_rel,
            }
        )

    export_manifest = {
        "schema": "medimg.camyla.input.manifest.v1",
        "platform_job_id": job_id,
        "dataset_id": manifest.get("dataset_id"),
        "dataset_code": manifest.get("dataset_code"),
        "dataset_name": manifest.get("dataset_name"),
        "task_type": "segmentation",
        "sample_count": len(exported_samples),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "input_root": str(input_root.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "samples": exported_samples,
        "platform_manifest": manifest,
    }
    context = _load_platform_context(dataset_id)
    if context:
        export_manifest["platform_context"] = context
    manifest_path = input_root / "manifest.json"
    manifest_path.write_text(json.dumps(export_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "platform_job_id": job_id,
        "input_dir": export_manifest["input_root"],
        "input_manifest_path": str(manifest_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "exported_sample_count": len(exported_samples),
        "export_manifest": export_manifest,
    }
