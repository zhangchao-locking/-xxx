import csv
import io
import json
import threading
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.research_auth import ResearchPrincipal
from app.models.research_dataset_member import ResearchDatasetMember
from app.models.research_experiment import ResearchExperiment
from app.models.study import Study
from app.services.feature_extraction_adapter import run_feature_extraction
from app.services.research_ml_service import run_ml_pipeline


def _member_feature_payload(mem: ResearchDatasetMember, inp: dict | None) -> tuple[dict, dict | None]:
    payload = json.loads(mem.anonymized_payload_json or "{}")
    prov = json.loads(mem.provenance_json or "{}")
    if prov.get("image_path"):
        payload["image_path"] = prov["image_path"]
    if prov.get("mask_path"):
        payload["mask_path"] = prov["mask_path"]
    if prov.get("image_abs"):
        payload["image_abs"] = prov["image_abs"]
    if prov.get("mask_abs"):
        payload["mask_abs"] = prov["mask_abs"]
    if prov.get("source_type") == "external_png_segmentation":
        payload.setdefault("modality", "PNG-2D")
        payload.setdefault("task_type", "segmentation")
    options = dict(inp or {})
    if prov.get("source_type") == "external_png_segmentation":
        options.setdefault("profile", "png_2d_basic")
    return payload, options


def create_experiment(
    db: Session,
    principal: ResearchPrincipal,
    dataset_id: int | None,
    experiment_type: str,
    name: str,
    input_params: dict | None,
) -> ResearchExperiment:
    row = ResearchExperiment(
        dataset_id=dataset_id,
        experiment_type=experiment_type,
        name=name,
        status="pending",
        progress=0,
        input_json=json.dumps(input_params or {}, ensure_ascii=False),
        created_by_user_id=principal.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    threading.Thread(target=_run_experiment, args=(row.id,), daemon=True).start()
    return row


def _merge_v2_samples(samples: list[dict]) -> dict:
    all_names: set[str] = set()
    for s in samples:
        for name in s.get("feature_names") or []:
            all_names.add(name)
        feats = (s.get("samples") or [{}])[0].get("features") if s.get("samples") else s.get("features")
        if isinstance(feats, dict):
            all_names.update(feats.keys())
    feature_names = sorted(all_names)
    merged_samples = []
    for s in samples:
        inner = (s.get("samples") or [s])[0]
        feats = inner.get("features") if isinstance(inner, dict) else {}
        if not isinstance(feats, dict):
            feats = {}
        merged_samples.append(
            {
                "study_instance_uid": inner.get("study_instance_uid") or s.get("study_instance_uid"),
                "features": {n: feats.get(n) for n in feature_names},
                "profile": inner.get("profile") or s.get("profile"),
                "extractor": inner.get("extractor") or s.get("extractor"),
            }
        )
    extractor = samples[0].get("extractor", "unknown") if samples else "none"
    profile = samples[0].get("profile", "ct_mr_3d_standard") if samples else "ct_mr_3d_standard"
    return {
        "schema": "medimg.research.features.v2",
        "profile": profile,
        "extractor": extractor,
        "feature_names": feature_names,
        "samples": merged_samples,
        "feature_count": len(feature_names),
        "sample_count": len(merged_samples),
    }


def _run_experiment(exp_id: int) -> None:
    db = SessionLocal()
    try:
        exp = db.get(ResearchExperiment, exp_id)
        if not exp:
            return
        exp.status = "running"
        exp.progress = 20
        db.commit()

        inp = json.loads(exp.input_json or "{}")
        if exp.experiment_type == "feature_extraction":
            if not exp.dataset_id:
                raise ValueError("dataset_id required for feature_extraction")
            members = db.scalars(
                select(ResearchDatasetMember).where(ResearchDatasetMember.dataset_id == exp.dataset_id)
            ).all()
            per_sample = []
            for mem in members:
                payload, opts = _member_feature_payload(mem, inp)
                per_sample.append(run_feature_extraction(mem.study_instance_uid, payload, opts))
            result = _merge_v2_samples(per_sample)
        elif exp.experiment_type == "png_segmentation_eval":
            if not exp.dataset_id:
                raise ValueError("dataset_id required for png_segmentation_eval")
            pred_dir = inp.get("prediction_dir")
            if not pred_dir:
                raise ValueError("prediction_dir required in input_params")
            from app.services.research_png_seg_eval import evaluate_png_segmentation_dataset

            result = evaluate_png_segmentation_dataset(db, exp.dataset_id, str(pred_dir))
        elif exp.experiment_type == "ml_modeling":
            if not exp.dataset_id:
                raise ValueError("dataset_id required for ml_modeling")
            members = db.scalars(
                select(ResearchDatasetMember).where(ResearchDatasetMember.dataset_id == exp.dataset_id)
            ).all()
            member_payloads = []
            for m in members:
                p = json.loads(m.anonymized_payload_json or "{}")
                p["study_instance_uid"] = m.study_instance_uid
                study = db.scalars(select(Study).where(Study.study_instance_uid == m.study_instance_uid)).first()
                if study and study.modalities:
                    p["modality"] = study.modalities.split(",")[0].strip()
                member_payloads.append(p)

            feature_result = None
            source_id = inp.get("feature_source_experiment_id")
            if source_id:
                src = db.get(ResearchExperiment, int(source_id))
                if not src or not src.result_json:
                    raise ValueError("feature_source_experiment_id not found or empty")
                feature_result = json.loads(src.result_json)
            else:
                per_sample = []
                for mem in members:
                    payload, opts = _member_feature_payload(mem, inp)
                    per_sample.append(run_feature_extraction(mem.study_instance_uid, payload, opts))
                feature_result = _merge_v2_samples(per_sample)

            result = run_ml_pipeline(feature_result, member_payloads, inp)
        else:
            result = {"schema": "medimg.research.experiment.v1", "type": exp.experiment_type, "status": "completed"}

        exp.status = "completed"
        exp.progress = 100
        exp.result_json = json.dumps(result, ensure_ascii=False)
        exp.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        exp = db.get(ResearchExperiment, exp_id)
        if exp:
            exp.status = "failed"
            exp.error_message = str(exc)[:2000]
            db.commit()
    finally:
        db.close()


def get_experiment(db: Session, exp_id: int) -> ResearchExperiment | None:
    return db.get(ResearchExperiment, exp_id)


def list_experiments(db: Session, dataset_id: int | None = None) -> list[ResearchExperiment]:
    q = select(ResearchExperiment).order_by(ResearchExperiment.id.desc())
    if dataset_id:
        q = q.where(ResearchExperiment.dataset_id == dataset_id)
    return list(db.scalars(q).all())


def export_features_csv(result: dict) -> str:
    buf = io.StringIO()
    names = result.get("feature_names") or []
    writer = csv.writer(buf)
    writer.writerow(["study_instance_uid", *names])
    for sample in result.get("samples") or []:
        feats = sample.get("features") or {}
        writer.writerow([sample.get("study_instance_uid"), *[feats.get(n) for n in names]])
    return buf.getvalue()


def export_features(result: dict, fmt: str) -> tuple[str, str, str]:
    if fmt == "csv":
        return export_features_csv(result), "text/csv", "features.csv"
    return json.dumps(result, ensure_ascii=False, indent=2), "application/json", "features.json"


def export_ml_result(result: dict, fmt: str) -> tuple[str, str, str]:
    if fmt == "txt":
        lines = [
            "Medical Imaging Platform — ML Experiment Summary",
            f"Model: {result.get('model_type')}",
            f"Samples: {result.get('sample_count')} (train {result.get('train_size')}, test {result.get('test_size')})",
            f"Features selected: {result.get('selected_feature_count')}",
            f"Label mode: {result.get('label_mode', '—')}",
        ]
        metrics = result.get("metrics") or {}
        for k in ("accuracy", "auc", "f1", "sensitivity", "specificity"):
            if k in metrics:
                lines.append(f"{k}: {metrics[k]}")
        cm = metrics.get("confusion_matrix")
        if cm:
            lines.append(f"Confusion matrix: {cm}")
        names = result.get("feature_names") or []
        if names:
            lines.append("Selected features: " + ", ".join(names[:30]))
        return "\n".join(lines) + "\n", "text/plain", "ml_summary.txt"
    if fmt == "csv":
        rows = [["metric", "value"]]
        for k, v in (result.get("metrics") or {}).items():
            if k not in ("roc", "confusion_matrix"):
                rows.append([k, v])
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerows(rows)
        return buf.getvalue(), "text/csv", "ml_metrics.csv"
    return json.dumps(result, ensure_ascii=False, indent=2), "application/json", "ml_result.json"
