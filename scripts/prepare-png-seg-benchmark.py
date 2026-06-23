"""Prepare mini PNG segmentation benchmark from F:\\archive into project data dir.

Usage:
  python scripts/prepare-png-seg-benchmark.py
  python scripts/prepare-png-seg-benchmark.py --sample-size 20 --seed 42
"""

from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit("Pillow required: pip install Pillow") from exc

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = Path(r"F:\archive")
DEFAULT_OUT = ROOT / "data" / "benchmarks" / "pancreas_png_mini"
IMG_ID_RE = re.compile(r"img_(\d+)\.png$", re.I)
MSK_ID_RE = re.compile(r"mask_(\d+)\.png$", re.I)


def extract_id(name: str, pattern: re.Pattern[str]) -> str | None:
    m = pattern.match(name)
    return m.group(1) if m else None


def scan_pairs(images_dir: Path, masks_dir: Path) -> tuple[list[dict], list[dict], list[dict]]:
    images = {extract_id(p.name, IMG_ID_RE): p for p in images_dir.glob("*.png") if extract_id(p.name, IMG_ID_RE)}
    masks = {extract_id(p.name, MSK_ID_RE): p for p in masks_dir.glob("*.png") if extract_id(p.name, MSK_ID_RE)}

    matched: list[dict] = []
    missing_mask: list[dict] = []
    for sid, img_path in sorted(images.items(), key=lambda x: int(x[0])):
        if sid in masks:
            matched.append({"id": sid, "image": str(img_path), "mask": str(masks[sid])})
        else:
            missing_mask.append({"id": sid, "image": str(img_path), "reason": "mask_missing"})

    orphan_masks = [
        {"id": sid, "mask": str(masks[sid]), "reason": "image_missing"}
        for sid in sorted(masks.keys(), key=lambda x: int(x))
        if sid not in images
    ]
    return matched, missing_mask, orphan_masks


def analyze_pair(image_path: Path, mask_path: Path) -> dict:
    with Image.open(image_path) as im:
        img_size = im.size
        img_mode = im.mode
    with Image.open(mask_path) as mk:
        mask_size = mk.size
        mask_mode = mk.mode
        pixels = list(mk.get_flattened_data()) if hasattr(mk, "get_flattened_data") else list(mk.getdata())
    unique_values = sorted(set(pixels))
    is_binary = len(unique_values) <= 2 and all(v in (0, 1, 255) or isinstance(v, int) and v in (0, 255) for v in unique_values)
    # grayscale masks may use 0/255
    if mask_mode in ("L", "1") and len(unique_values) <= 2:
        norm = {0 if v == 0 else 255 for v in unique_values}
        is_binary = norm.issubset({0, 255})

    size_mismatch = img_size != mask_size
    return {
        "image_size": list(img_size),
        "mask_size": list(mask_size),
        "image_mode": img_mode,
        "mask_mode": mask_mode,
        "size_mismatch": size_mismatch,
        "is_binary": is_binary,
        "unique_mask_values": unique_values[:20],
        "unique_mask_value_count": len(unique_values),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare pancreas PNG mini benchmark")
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sample-size", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--include-negative", type=int, default=0, help="Optional negative samples (no mask)")
    args = parser.parse_args()

    img_pos = args.archive / "images" / "positive"
    msk_pos = args.archive / "masks" / "positive"
    if not img_pos.is_dir() or not msk_pos.is_dir():
        print(f"Archive dirs not found: {img_pos} / {msk_pos}")
        return 1

    matched, missing_mask, orphan_masks = scan_pairs(img_pos, msk_pos)
    print(f"Scanned positive: matched={len(matched)} missing_mask={len(missing_mask)} orphan_masks={len(orphan_masks)}")

    if len(matched) < args.sample_size:
        print(f"Not enough matched pairs ({len(matched)}) for sample size {args.sample_size}")
        return 1

    rng = random.Random(args.seed)
    selected = rng.sample(matched, args.sample_size)
    selected.sort(key=lambda x: int(x["id"]))

    out_images = args.out / "images"
    out_masks = args.out / "masks"
    out_images.mkdir(parents=True, exist_ok=True)
    out_masks.mkdir(parents=True, exist_ok=True)

    # Clear previous benchmark copies (not archive)
    for d in (out_images, out_masks):
        for f in d.glob("case_*.png"):
            f.unlink()

    samples: list[dict] = []
    size_mismatch: list[dict] = []
    non_binary_masks: list[dict] = []

    for idx, row in enumerate(selected, start=1):
        case_name = f"case_{idx:04d}.png"
        src_img = Path(row["image"])
        src_msk = Path(row["mask"])
        dst_img = out_images / case_name
        dst_msk = out_masks / case_name
        shutil.copy2(src_img, dst_img)
        shutil.copy2(src_msk, dst_msk)

        analysis = analyze_pair(dst_img, dst_msk)
        if analysis["size_mismatch"]:
            size_mismatch.append({"case_id": f"case_{idx:04d}", "source_id": row["id"], **analysis})
        if not analysis["is_binary"]:
            non_binary_masks.append(
                {
                    "case_id": f"case_{idx:04d}",
                    "source_id": row["id"],
                    "unique_mask_values": analysis["unique_mask_values"],
                    "unique_mask_value_count": analysis["unique_mask_value_count"],
                }
            )

        rel_img = dst_img.relative_to(ROOT).as_posix()
        rel_msk = dst_msk.relative_to(ROOT).as_posix()
        sample_uid = f"PNG-SEG.pancreas.{case_name.replace('.png', '')}"
        samples.append(
            {
                "sample_id": f"case_{idx:04d}",
                "study_instance_uid": sample_uid,
                "source_image_id": row["id"],
                "source_image_name": src_img.name,
                "source_mask_name": src_msk.name,
                "image_path": rel_img,
                "mask_path": rel_msk,
                "label_type": "binary_mask",
                "source_type": "external_png_segmentation",
                "has_mask": True,
                "cohort": "positive",
                **analysis,
            }
        )

    manifest = {
        "schema": "medimg.research.benchmark.png_segmentation.v1",
        "dataset_name": "Pancreas PNG Mini Benchmark",
        "dataset_code_hint": "BENCH-PANCREAS-PNG-MINI",
        "task_type": "segmentation",
        "modality": "PNG-2D",
        "description": "20-pair positive PNG+mask subset from F:\\archive for research portal segmentation validation",
        "source_archive": str(args.archive),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": len(samples),
        "samples": samples,
    }

    validation_report = {
        "schema": "medimg.research.benchmark.validation.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "archive_root": str(args.archive),
        "output_root": str(args.out),
        "total_scanned_images": len(list(img_pos.glob("*.png"))),
        "total_scanned_masks": len(list(msk_pos.glob("*.png"))),
        "matched_pairs_in_archive": len(matched),
        "sampled_count": len(samples),
        "sample_seed": args.seed,
        "sampled_source_ids": [s["source_image_id"] for s in samples],
        "missing_pair_samples": missing_mask[:50],
        "missing_pair_count": len(missing_mask),
        "orphan_mask_count": len(orphan_masks),
        "size_mismatch_samples": size_mismatch,
        "non_binary_mask_samples": non_binary_masks,
        "all_pairs_valid": len(size_mismatch) == 0 and len(samples) == args.sample_size,
        "pairing_success_rate": len(matched) / max(1, len(list(img_pos.glob("*.png")))),
    }

    manifest_path = args.out / "manifest.json"
    report_path = args.out / "validation_report.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path.write_text(json.dumps(validation_report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote {manifest_path}")
    print(f"Wrote {report_path}")
    print(f"Sampled source ids: {validation_report['sampled_source_ids']}")
    print(f"Size mismatches: {len(size_mismatch)}, non-binary masks: {len(non_binary_masks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
