"""Round-2 acceptance: real PNG predictions + feature extraction on dataset #5.

Usage:
  python scripts/run-png-round2-acceptance.py
  python scripts/run-png-round2-acceptance.py --skip-inference
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "data" / "benchmarks" / "pancreas_png_mini"
PRED_REAL = BENCHMARK / "predictions_real"
EVAL_JSON = BENCHMARK / "eval_predictions_real.json"
REPORT_JSON = BENCHMARK / "round2_acceptance_report.json"
DATASET_ID = 5


def _run(cmd: list[str]) -> int:
    print(">>", " ".join(cmd))
    return subprocess.call(cmd, cwd=ROOT)


def _wait_experiment(exp_id: int, timeout: int = 300) -> dict:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.core.database import SessionLocal
    from app.models.research_experiment import ResearchExperiment

    db = SessionLocal()
    try:
        deadline = time.time() + timeout
        while time.time() < deadline:
            exp = db.get(ResearchExperiment, exp_id)
            if not exp:
                return {"error": "experiment not found"}
            if exp.status in ("completed", "failed"):
                result = json.loads(exp.result_json or "{}") if exp.result_json else None
                return {
                    "id": exp.id,
                    "type": exp.experiment_type,
                    "status": exp.status,
                    "error_message": exp.error_message,
                    "result_schema": result.get("schema") if result else None,
                    "result_summary": _summarize_result(exp.experiment_type, result),
                }
            time.sleep(1.5)
        return {"error": "timeout", "id": exp_id}
    finally:
        db.close()


def _summarize_result(exp_type: str, result: dict | None) -> dict:
    if not result:
        return {}
    if result.get("schema") == "medimg.research.png_segmentation_eval.v1":
        agg = result.get("aggregate") or {}
        return {
            "evaluated_ok": result.get("summary", {}).get("evaluated_ok"),
            "dice_mean": (agg.get("dice") or {}).get("mean"),
            "iou_mean": (agg.get("iou") or {}).get("mean"),
        }
    if result.get("schema") == "medimg.research.features.v2":
        return {
            "extractor": result.get("extractor"),
            "feature_count": result.get("feature_count"),
            "sample_count": result.get("sample_count"),
            "feature_names_sample": (result.get("feature_names") or [])[:8],
        }
    return {"schema": result.get("schema")}


def _create_experiment(exp_type: str, name: str, input_params: dict) -> int:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.core.database import SessionLocal
    from app.core.research_auth import ensure_dev_users, ResearchPrincipal
    from app.models.research_user import ResearchUser
    from app.services.research_experiment_service import create_experiment
    from sqlalchemy import select

    db = SessionLocal()
    try:
        ensure_dev_users(db)
        user = db.scalars(select(ResearchUser).where(ResearchUser.username == "researcher")).first()
        principal = ResearchPrincipal(user_id=user.id, username=user.username, role=user.role)
        exp = create_experiment(db, principal, DATASET_ID, exp_type, name, input_params)
        return exp.id
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-inference", action="store_true")
    parser.add_argument("--dataset-id", type=int, default=DATASET_ID)
    args = parser.parse_args()

    report: dict = {
        "schema": "medimg.research.round2_acceptance.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_id": args.dataset_id,
        "steps": [],
    }

    if not args.skip_inference:
        code = _run([sys.executable, "scripts/run-png-seg-inference-real.py"])
        report["steps"].append({"step": "inference", "exit_code": code})
        if code != 0:
            report["status"] = "failed_inference"
            REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            return code
    else:
        report["steps"].append({"step": "inference", "skipped": True})

    if not PRED_REAL.is_dir() or not list(PRED_REAL.glob("case_*.png")):
        print("predictions_real missing")
        return 1

    code = _run(
        [
            sys.executable,
            "scripts/run-png-seg-eval.py",
            "--dataset-id",
            str(args.dataset_id),
            "--prediction-dir",
            str(PRED_REAL.relative_to(ROOT)),
            "--output",
            str(EVAL_JSON.relative_to(ROOT)),
        ]
    )
    eval_summary = {}
    if EVAL_JSON.is_file():
        eval_summary = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    report["steps"].append(
        {
            "step": "segmentation_eval_sync",
            "exit_code": code,
            "output_file": str(EVAL_JSON),
            "summary": eval_summary.get("summary"),
            "aggregate": eval_summary.get("aggregate"),
        }
    )

    seg_exp_id = _create_experiment(
        "png_segmentation_eval",
        f"round2-seg-eval-real-{int(time.time())}",
        {"prediction_dir": PRED_REAL.relative_to(ROOT).as_posix()},
    )
    seg_wait = _wait_experiment(seg_exp_id)
    report["steps"].append({"step": "segmentation_eval_experiment", "experiment_id": seg_exp_id, **seg_wait})

    feat_exp_id = _create_experiment(
        "feature_extraction",
        f"round2-feature-png-{int(time.time())}",
        {"profile": "png_2d_basic"},
    )
    feat_wait = _wait_experiment(feat_exp_id)
    report["steps"].append({"step": "feature_extraction_experiment", "experiment_id": feat_exp_id, **feat_wait})

    seg_ok = seg_wait.get("status") == "completed"
    feat_ok = feat_wait.get("status") == "completed"
    feat_real = feat_wait.get("result_summary", {}).get("extractor", "").startswith("png_basic")
    report["status"] = "pass" if seg_ok and feat_ok and feat_real else "partial"
    report["capabilities"] = {
        "real_segmentation_eval": seg_ok,
        "png_feature_extraction": feat_ok and feat_real,
        "extractor": feat_wait.get("result_summary", {}).get("extractor"),
    }

    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {REPORT_JSON}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
