"""Create identity prediction masks for PNG seg eval smoke test (copies GT masks)."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "data" / "benchmarks" / "pancreas_png_mini" / "manifest.json"
DEFAULT_OUT = ROOT / "data" / "benchmarks" / "pancreas_png_mini" / "predictions_identity"


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare identity prediction masks from GT")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    import json

    if not args.manifest.is_file():
        print(f"manifest not found: {args.manifest}")
        return 1

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    for f in args.out.glob("case_*.png"):
        f.unlink()

    n = 0
    for sample in manifest.get("samples") or []:
        sid = sample.get("sample_id")
        mask_rel = sample.get("mask_path")
        if not sid or not mask_rel:
            continue
        src = (ROOT / mask_rel).resolve()
        dst = args.out / f"{sid}.png"
        shutil.copy2(src, dst)
        n += 1

    print(f"Wrote {n} prediction masks to {args.out}")
    print(f"Use prediction_dir: {args.out.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
