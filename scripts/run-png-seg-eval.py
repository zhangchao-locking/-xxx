"""Run PNG segmentation evaluation against a registered benchmark dataset.

Usage:
  python scripts/run-png-seg-eval.py --dataset-id 5
  python scripts/run-png-seg-eval.py --dataset-id 5 --prediction-dir data/benchmarks/pancreas_png_mini/predictions_identity
  python scripts/run-png-seg-eval.py --dataset-id 5 --api http://127.0.0.1:8002
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

DEFAULT_PRED = ROOT / "data" / "benchmarks" / "pancreas_png_mini" / "predictions_identity"


def run_db(dataset_id: int, prediction_dir: Path, output: Path | None) -> tuple[dict, int]:
    from app.core.database import SessionLocal
    from app.services.research_png_seg_eval import evaluate_png_segmentation_dataset

    rel = prediction_dir.relative_to(ROOT).as_posix() if prediction_dir.is_relative_to(ROOT) else str(prediction_dir)
    db = SessionLocal()
    try:
        result = evaluate_png_segmentation_dataset(db, dataset_id, rel)
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Wrote {output}")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        code = 0 if result["summary"]["failed"] == 0 else 1
        return result, code
    finally:
        db.close()


def run_api(api_base: str, dataset_id: int, prediction_dir: Path, output: Path | None) -> tuple[dict, int]:
    import httpx

    rel = prediction_dir.relative_to(ROOT).as_posix() if prediction_dir.is_relative_to(ROOT) else str(prediction_dir)
    headers = {"X-Research-User": "researcher", "X-Research-Role": "researcher"}
    url = f"{api_base.rstrip('/')}/api/research/datasets/{dataset_id}/segmentation-eval"
    with httpx.Client(timeout=120.0) as client:
        resp = client.post(url, json={"prediction_dir": rel}, headers=headers)
        resp.raise_for_status()
        result = resp.json()
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Wrote {output}")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return result, 0


def main() -> int:
    parser = argparse.ArgumentParser(description="PNG segmentation eval runner")
    parser.add_argument("--dataset-id", type=int, default=5)
    parser.add_argument("--prediction-dir", type=Path, default=DEFAULT_PRED)
    parser.add_argument("--api", default=None)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write eval JSON (default: benchmark dir/eval_<prediction_dir_name>.json)",
    )
    args = parser.parse_args()

    if not args.prediction_dir.is_dir():
        print(f"prediction_dir not found: {args.prediction_dir}")
        print("Run: python scripts/prepare-png-predictions-smoke.py or run-png-seg-inference-real.py")
        return 1

    out = args.output
    if out is None:
        out = DEFAULT_PRED.parent / f"eval_{args.prediction_dir.name}.json"

    if args.api:
        _, code = run_api(args.api, args.dataset_id, args.prediction_dir, out)
        return code
    _, code = run_db(args.dataset_id, args.prediction_dir, out)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
