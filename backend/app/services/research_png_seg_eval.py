"""PNG segmentation mask evaluation (Dice / IoU / Precision / Recall)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_dataset import ResearchDataset
from app.models.research_dataset_member import ResearchDatasetMember

EVALUATOR_VERSION = "1.1.0"


class SegEvalError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _resolve_path(raw: str) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p.resolve()
    return (project_root() / raw).resolve()


def load_binary_mask(path: Path) -> tuple[np.ndarray, dict[str, Any]]:
    if not path.is_file():
        raise SegEvalError("prediction_missing", f"file not found: {path}")
    try:
        with Image.open(path) as im:
            arr = np.array(im.convert("L"))
    except Exception as exc:
        raise SegEvalError("mask_read_error", f"cannot read {path}: {exc}") from exc

    unique = np.unique(arr)
    meta = {
        "unique_values": [int(v) for v in unique[:20]],
        "unique_count": int(len(unique)),
        "shape": [int(arr.shape[1]), int(arr.shape[0])],
    }
    if len(unique) > 2:
        meta["is_binary"] = False
        binary = arr > 0
    else:
        meta["is_binary"] = True
        if set(int(v) for v in unique).issubset({0, 1}):
            binary = arr.astype(bool)
        else:
            binary = arr > 127
    return binary, meta


def compute_metrics(gt: np.ndarray, pred: np.ndarray) -> dict[str, float | None]:
    if gt.shape != pred.shape:
        raise SegEvalError(
            "size_mismatch",
            f"shape mismatch gt={gt.shape} pred={pred.shape}",
        )
    gt_flat = gt.astype(bool).ravel()
    pred_flat = pred.astype(bool).ravel()
    tp = int(np.logical_and(gt_flat, pred_flat).sum())
    fp = int(np.logical_and(~gt_flat, pred_flat).sum())
    fn = int(np.logical_and(gt_flat, ~pred_flat).sum())
    gt_sum = int(gt_flat.sum())
    pred_sum = int(pred_flat.sum())

    if gt_sum == 0 and pred_sum == 0:
        return {"dice": 1.0, "iou": 1.0, "precision": 1.0, "recall": 1.0, "tp": tp, "fp": fp, "fn": fn}
    if gt_sum == 0:
        raise SegEvalError("empty_ground_truth", "ground truth mask is empty")
    if pred_sum == 0:
        return {"dice": 0.0, "iou": 0.0, "precision": 0.0, "recall": 0.0, "tp": tp, "fp": fp, "fn": fn}

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    dice = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else 0.0
    return {
        "dice": float(dice),
        "iou": float(iou),
        "precision": float(precision),
        "recall": float(recall),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def _aggregate(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"mean": None, "median": None, "min": None, "max": None, "count": 0}
    arr = np.asarray(values, dtype=float)
    return {
        "mean": float(np.mean(arr)),
        "median": float(np.median(arr)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "count": int(len(arr)),
    }


def _normalize_case_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "case_id": row.get("sample_id") or row.get("case_id"),
        "study_instance_uid": row.get("study_instance_uid"),
        "gt_path": row.get("ground_truth_path") or row.get("gt_path"),
        "pred_path": row.get("prediction_path") or row.get("pred_path"),
        "dice": row.get("dice"),
        "iou": row.get("iou"),
        "precision": row.get("precision"),
        "recall": row.get("recall"),
        "status": row.get("status"),
        "error_code": row.get("error_code"),
        "error": row.get("error"),
    }


def evaluate_png_segmentation_dataset(
    db: Session,
    dataset_id: int,
    prediction_dir: str,
    *,
    threshold: float = 0.5,
    inference_run_config: str | None = None,
) -> dict[str, Any]:
    ds = db.get(ResearchDataset, dataset_id)
    if not ds:
        raise ValueError("dataset not found")

    pred_root = _resolve_path(prediction_dir)
    if not pred_root.is_dir():
        raise ValueError(f"prediction_dir not found: {prediction_dir}")

    members = db.scalars(
        select(ResearchDatasetMember).where(ResearchDatasetMember.dataset_id == dataset_id)
    ).all()

    per_case: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    dice_vals: list[float] = []
    iou_vals: list[float] = []
    prec_vals: list[float] = []
    rec_vals: list[float] = []
    predictions_found = 0

    for mem in members:
        prov = json.loads(mem.provenance_json or "{}")
        sample_id = prov.get("sample_id")
        if not sample_id:
            item = {
                "case_id": None,
                "study_instance_uid": mem.study_instance_uid,
                "code": "missing_sample_id",
                "message": "provenance missing sample_id",
            }
            anomalies.append(item)
            failures.append(item)
            continue

        gt_rel = prov.get("mask_path") or prov.get("mask_abs")
        if not gt_rel:
            item = {
                "case_id": sample_id,
                "study_instance_uid": mem.study_instance_uid,
                "code": "missing_gt_path",
                "message": "no mask_path in provenance",
            }
            anomalies.append(item)
            failures.append(item)
            continue

        gt_path = _resolve_path(str(gt_rel))
        pred_path = pred_root / f"{sample_id}.png"
        if pred_path.is_file():
            predictions_found += 1

        row: dict[str, Any] = {
            "sample_id": sample_id,
            "case_id": sample_id,
            "study_instance_uid": mem.study_instance_uid,
            "ground_truth_path": str(gt_path),
            "gt_path": str(gt_path),
            "prediction_path": str(pred_path),
            "pred_path": str(pred_path),
            "status": "pending",
        }

        try:
            gt_bin, gt_meta = load_binary_mask(gt_path)
            pred_bin, pred_meta = load_binary_mask(pred_path)
            if not gt_meta.get("is_binary"):
                anomalies.append(
                    {
                        "case_id": sample_id,
                        "code": "non_binary_mask",
                        "target": "ground_truth",
                        "unique_values": gt_meta.get("unique_values"),
                    }
                )
            if not pred_meta.get("is_binary"):
                anomalies.append(
                    {
                        "case_id": sample_id,
                        "code": "non_binary_mask",
                        "target": "prediction",
                        "unique_values": pred_meta.get("unique_values"),
                    }
                )
            metrics = compute_metrics(gt_bin, pred_bin)
            row.update(metrics)
            row["status"] = "ok"
            row["gt_meta"] = gt_meta
            row["pred_meta"] = pred_meta
            dice_vals.append(float(metrics["dice"]))  # type: ignore[arg-type]
            iou_vals.append(float(metrics["iou"]))  # type: ignore[arg-type]
            prec_vals.append(float(metrics["precision"]))  # type: ignore[arg-type]
            rec_vals.append(float(metrics["recall"]))  # type: ignore[arg-type]
        except SegEvalError as exc:
            row["status"] = "failed"
            row["error_code"] = exc.code
            row["error"] = str(exc)
            item = {
                "case_id": sample_id,
                "study_instance_uid": mem.study_instance_uid,
                "code": exc.code,
                "message": str(exc),
            }
            anomalies.append(item)
            failures.append(item)
        except Exception as exc:
            row["status"] = "failed"
            row["error_code"] = "unexpected"
            row["error"] = str(exc)[:500]
            item = {
                "case_id": sample_id,
                "code": "unexpected",
                "message": str(exc)[:500],
            }
            anomalies.append(item)
            failures.append(item)

        per_case.append(row)

    evaluated = sum(1 for r in per_case if r.get("status") == "ok")
    failed = sum(1 for r in per_case if r.get("status") == "failed")
    total_cases = len(per_case)
    cases = [_normalize_case_row(r) for r in per_case]

    run_cfg_path = pred_root / "run_config.json"
    inference_meta = None
    if run_cfg_path.is_file():
        try:
            inference_meta = json.loads(run_cfg_path.read_text(encoding="utf-8"))
        except Exception:
            inference_meta = {"path": str(run_cfg_path)}

    return {
        "schema": "medimg.research.png_segmentation_eval.v1",
        "dataset_id": dataset_id,
        "dataset_code": ds.code,
        "dataset_name": ds.name,
        "prediction_dir": str(pred_root),
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "evaluator_version": EVALUATOR_VERSION,
        "threshold_note": f"binary threshold applied when loading masks; param={threshold}",
        "inference_run_config": inference_run_config or (str(run_cfg_path) if run_cfg_path.is_file() else None),
        "inference_meta": inference_meta,
        "prediction_coverage": {
            "expected": total_cases,
            "found": predictions_found,
            "missing": max(0, total_cases - predictions_found),
            "ratio": float(predictions_found / total_cases) if total_cases else 0.0,
        },
        "summary": {
            "total_cases": total_cases,
            "evaluated_ok": evaluated,
            "failed": failed,
            "anomaly_count": len(anomalies),
        },
        "aggregate": {
            "dice": _aggregate(dice_vals),
            "iou": _aggregate(iou_vals),
            "precision": _aggregate(prec_vals),
            "recall": _aggregate(rec_vals),
        },
        "cases": cases,
        "failures": failures,
        "per_case": per_case,
        "anomalies": anomalies,
    }
