#!/usr/bin/env python3
"""
Prepare 5~6 TN3K US native JPG/PNG samples for platform workbench (no Orthanc import).

Copies images from US_TN3K_ROOT_DIR when available; otherwise writes synthetic demo frames.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Install: pip install pillow")
    sys.exit(1)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "us-native-samples"
MANIFEST = OUT / "manifest.json"
IMAGES = OUT / "images"


def _find_tn3k_images(src: Path, limit: int) -> list[Path]:
    patterns = ("*.jpg", "*.jpeg", "*.png", "*.JPG", "*.PNG")
    found: list[Path] = []
    for pat in patterns:
        found.extend(src.rglob(pat))
    found = sorted({p.resolve() for p in found if p.is_file()})
    return found[:limit]


def _synthetic_frame(idx: int, out: Path, size: tuple[int, int] = (640, 480)) -> None:
    w, h = size
    img = Image.new("RGB", (w, h), (28, 36, 48))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        g = int(40 + 30 * (y / max(h - 1, 1)))
        draw.line([(0, y), (w, y)], fill=(g, g, g + 8))
    draw.ellipse([w // 4, h // 5, 3 * w // 4, 4 * h // 5], outline=(90, 120, 150), width=2)
    draw.ellipse([w // 2 - 40, h // 2 - 30, w // 2 + 50, h // 2 + 40], outline=(200, 90, 90), width=2)
    label = f"US Native Demo #{idx:02d}"
    draw.text((12, 12), label, fill=(180, 200, 220))
    draw.text((12, h - 24), "MedImg synthetic — not clinical", fill=(120, 130, 140))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=92)


def main() -> int:
    p = argparse.ArgumentParser(description="Setup US native 2D sample images")
    p.add_argument(
        "--source",
        default=os.environ.get("US_TN3K_ROOT_DIR", ""),
        help="TN3K project root to copy JPG/PNG from (optional)",
    )
    p.add_argument("--count", type=int, default=6, help="Number of samples (5~6)")
    args = p.parse_args()

    if not MANIFEST.is_file():
        print(f"Missing manifest: {MANIFEST}")
        return 2

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    samples = manifest.get("samples") or []
    if not samples:
        print("manifest has no samples")
        return 2

    count = min(args.count, len(samples))
    samples = samples[:count]
    manifest["samples"] = samples
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    src_root = Path(args.source).resolve() if args.source else None
    tn3k_files: list[Path] = []
    if src_root and src_root.is_dir():
        tn3k_files = _find_tn3k_images(src_root, count)
        print(f"Found {len(tn3k_files)} TN3K images under {src_root}")

    IMAGES.mkdir(parents=True, exist_ok=True)
    for i, entry in enumerate(samples, 1):
        rel = entry.get("image_file") or f"images/us_sample_{i:02d}.jpg"
        out = OUT / rel
        if i <= len(tn3k_files):
            shutil.copy2(tn3k_files[i - 1], out)
            print("copied", tn3k_files[i - 1].name, "->", out.relative_to(ROOT))
        elif out.is_file():
            print("keep existing", out.relative_to(ROOT))
        else:
            _synthetic_frame(i, out)
            print("wrote synthetic", out.relative_to(ROOT))

    print(f"Ready: {count} US native samples in {OUT}")
    print("No Orthanc import required — worklist registers via backend on startup.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
