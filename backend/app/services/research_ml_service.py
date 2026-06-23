"""Feature selection + classical ML for research experiments."""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

try:
    from sklearn.feature_selection import SelectFromModel

    HAS_LASSO = True
except ImportError:
    HAS_LASSO = False


def _synthetic_label(study_uid: str) -> int:
    """Demo-only label when dataset has no outcome field."""
    h = int(hashlib.sha256(study_uid.encode()).hexdigest(), 16)
    return h % 2


def _infer_modality(study_uid: str, payload: dict) -> str:
    mod = str(payload.get("modality") or payload.get("primary_modality") or "").upper()
    if mod:
        return mod.split(",")[0].strip()
    uid = study_uid.upper()
    if ".US.NATIVE." in uid or "US-DEMO" in uid:
        return "US"
    if "BRATS" in uid:
        return "MR"
    return "CT"


def _labels_from_payloads(samples: list[dict], params: dict) -> np.ndarray:
    mode = params.get("label_mode", "synthetic_demo")
    field = params.get("label_field", "outcome_label")
    labels_map = params.get("labels") or {}

    y: list[int] = []
    for s in samples:
        uid = s.get("study_instance_uid") or ""
        if uid in labels_map:
            y.append(int(labels_map[uid]))
            continue
        payload = s.get("payload") or {}
        if mode == "payload_field" and field in payload:
            y.append(int(payload[field]))
        elif mode == "modality_binary":
            mod = _infer_modality(uid, payload)
            y.append(0 if mod == "CT" else 1)
        elif mode == "platform_proxy":
            proxies = payload.get("platform_proxies") or {}
            y.append(int(proxies.get("has_ai_segmentation", 0)))
        else:
            y.append(_synthetic_label(uid))
    return np.array(y, dtype=int)


def _to_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _matrix_from_feature_result(result: dict) -> tuple[list[str], np.ndarray, list[str]]:
    names = result.get("feature_names") or []
    samples = result.get("samples") or []
    uids = [s.get("study_instance_uid") or f"s{i}" for i, s in enumerate(samples)]
    numeric_names = []
    for n in names:
        if any(_to_float((s.get("features") or {}).get(n)) is not None for s in samples):
            numeric_names.append(n)
    rows = []
    for s in samples:
        feats = s.get("features") or {}
        rows.append([_to_float(feats.get(n)) or 0.0 for n in numeric_names])
    X = np.array(rows, dtype=float) if rows else np.zeros((0, len(numeric_names)))
    return numeric_names, X, uids


def _attach_payloads(samples: list[dict], payloads: list[dict]) -> list[dict]:
    by_uid = {p.get("study_instance_uid"): p for p in payloads if p.get("study_instance_uid")}
    out = []
    for s in samples:
        uid = s.get("study_instance_uid")
        out.append({**s, "payload": by_uid.get(uid, {})})
    return out


def select_features(
    X: np.ndarray,
    y: np.ndarray,
    feature_names: list[str],
    method: str,
    *,
    top_k: int = 20,
    variance_threshold: float = 0.0,
    correlation_threshold: float = 0.95,
) -> tuple[list[str], np.ndarray, dict]:
    meta: dict[str, Any] = {"method": method, "input_feature_count": len(feature_names)}
    if X.shape[0] < 2 or X.shape[1] == 0:
        return feature_names, X, meta

    names = list(feature_names)

    if method in ("variance", "variance_filter"):
        vt = VarianceThreshold(threshold=variance_threshold)
        X = vt.fit_transform(X)
        support = vt.get_support()
        names = [n for n, keep in zip(names, support) if keep]
        meta["after_variance"] = len(names)

    if method == "correlation" and X.shape[1] > 1:
        corr = np.corrcoef(X, rowvar=False)
        keep: list[int] = []
        dropped: set[int] = set()
        for i in range(corr.shape[0]):
            if i in dropped:
                continue
            keep.append(i)
            for j in range(i + 1, corr.shape[0]):
                if j in dropped:
                    continue
                if abs(corr[i, j]) >= correlation_threshold:
                    dropped.add(j)
        names = [names[i] for i in keep]
        X = X[:, keep]
        meta["after_correlation"] = len(names)

    if method == "univariate" and X.shape[1] > 0 and len(np.unique(y)) > 1:
        k = min(top_k, X.shape[1])
        skb = SelectKBest(f_classif, k=max(1, k))
        X = skb.fit_transform(X, y)
        support = skb.get_support()
        names = [n for n, keep in zip(names, support) if keep]
        meta["top_k"] = top_k

    if method == "lasso" and HAS_LASSO and X.shape[1] > 0 and len(np.unique(y)) > 1:
        lasso = LogisticRegression(penalty="l1", solver="liblinear", max_iter=2000, C=0.5)
        lasso.fit(X, y)
        sel = SelectFromModel(lasso, prefit=True, max_features=top_k)
        support = sel.get_support()
        names = [n for n, keep in zip(names, support) if keep]
        X = X[:, support]
        meta["lasso_nonzero"] = int(support.sum())

    if method == "mrmr":
        meta["note"] = "mRMR reserved — falling back to univariate SelectKBest"
        k = min(top_k, X.shape[1])
        if X.shape[1] > 0 and len(np.unique(y)) > 1:
            skb = SelectKBest(f_classif, k=max(1, k))
            X = skb.fit_transform(X, y)
            support = skb.get_support()
            names = [n for n, keep in zip(names, support) if keep]

    meta["selected_feature_count"] = len(names)
    return names, X, meta


def train_model(
    X: np.ndarray,
    y: np.ndarray,
    feature_names: list[str],
    model_type: str,
    params: dict,
) -> dict[str, Any]:
    if X.shape[0] < 4:
        raise ValueError("need at least 4 samples for train/test split")
    if len(np.unique(y)) < 2:
        raise ValueError("need at least 2 classes in labels")

    test_size = float(params.get("test_size", 0.25))
    random_state = int(params.get("random_state", 42))
    from collections import Counter

    class_counts = Counter(y.tolist())
    split_kw: dict[str, Any] = {"test_size": test_size, "random_state": random_state}
    if len(class_counts) > 1 and min(class_counts.values()) >= 2:
        split_kw["stratify"] = y
    X_train, X_test, y_train, y_test = train_test_split(X, y, **split_kw)

    model_type = model_type.lower()
    if model_type in ("logistic", "logistic_regression", "lr"):
        clf: Any = LogisticRegression(max_iter=2000)
    elif model_type in ("svm", "svc"):
        clf = SVC(probability=True, kernel=params.get("svm_kernel", "rbf"))
    elif model_type in ("rf", "random_forest", "randomforest"):
        clf = RandomForestClassifier(n_estimators=int(params.get("n_estimators", 100)), random_state=random_state)
    elif model_type in ("xgboost", "xgb"):
        try:
            from xgboost import XGBClassifier

            clf = XGBClassifier(
                n_estimators=int(params.get("n_estimators", 100)),
                eval_metric="logloss",
                random_state=random_state,
            )
        except ImportError as exc:
            raise ValueError("xgboost not installed — use logistic_regression or random_forest") from exc
    else:
        raise ValueError(f"unsupported model_type: {model_type}")

    pipe = Pipeline([("scaler", StandardScaler()), ("clf", clf)])
    pipe.fit(X_train, y_train)
    y_pred = pipe.predict(X_test)
    y_prob = None
    if hasattr(pipe.named_steps["clf"], "predict_proba"):
        proba = pipe.predict_proba(X_test)
        if proba.shape[1] > 1:
            y_prob = proba[:, 1]
        elif proba.shape[1] == 1:
            y_prob = proba[:, 0]

    cm = confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist()
    metrics: dict[str, Any] = {
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "f1": float(f1_score(y_test, y_pred, average="binary", zero_division=0)),
    }
    if y_prob is not None and len(np.unique(y_test)) > 1:
        metrics["auc"] = float(roc_auc_score(y_test, y_prob))
        fpr, tpr, _ = roc_curve(y_test, y_prob)
        metrics["roc"] = {"fpr": [float(x) for x in fpr[:50]], "tpr": [float(x) for x in tpr[:50]]}
    else:
        metrics["auc"] = None
        metrics["roc"] = None

    cm_arr = confusion_matrix(y_test, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm_arr[0, 0]), int(cm_arr[0, 1]), int(cm_arr[1, 0]), int(cm_arr[1, 1]))
    metrics["sensitivity"] = float(tp / (tp + fn)) if (tp + fn) else 0.0
    metrics["specificity"] = float(tn / (tn + fp)) if (tn + fp) else 0.0
    metrics["confusion_matrix"] = cm
    report = classification_report(y_test, y_pred, labels=[0, 1], zero_division=0, output_dict=True)
    metrics["classification_report"] = {
        "0": report.get("0", {}),
        "1": report.get("1", {}),
        "accuracy": report.get("accuracy"),
        "macro_avg": report.get("macro avg", {}),
        "weighted_avg": report.get("weighted avg", {}),
    }

    importances = None
    clf_step = pipe.named_steps["clf"]
    if hasattr(clf_step, "feature_importances_"):
        importances = [float(x) for x in clf_step.feature_importances_]
    elif hasattr(clf_step, "coef_"):
        importances = [float(abs(x)) for x in clf_step.coef_.ravel()]

    return {
        "schema": "medimg.research.ml.v1",
        "experiment_type": "ml_modeling",
        "model_type": model_type,
        "feature_names": feature_names,
        "selected_feature_count": len(feature_names),
        "sample_count": int(X.shape[0]),
        "train_size": int(X_train.shape[0]),
        "test_size": int(X_test.shape[0]),
        "metrics": metrics,
        "feature_importances": importances,
    }


def run_ml_pipeline(feature_result: dict, member_payloads: list[dict], params: dict) -> dict[str, Any]:
    names, X, uids = _matrix_from_feature_result(feature_result)
    samples = feature_result.get("samples") or []
    enriched = _attach_payloads(samples, member_payloads)
    for i, s in enumerate(enriched):
        s["study_instance_uid"] = uids[i]
    y = _labels_from_payloads(enriched, params)

    selection = params.get("selection_method", "variance")
    sel_names, X_sel, sel_meta = select_features(
        X,
        y,
        names,
        selection,
        top_k=int(params.get("top_k", 20)),
        variance_threshold=float(params.get("variance_threshold", 0.0)),
        correlation_threshold=float(params.get("correlation_threshold", 0.95)),
    )

    model_type = params.get("model_type", "logistic_regression")
    ml_result = train_model(X_sel, y, sel_names, model_type, params)
    ml_result["selection"] = sel_meta
    ml_result["label_mode"] = params.get("label_mode", "synthetic_demo")
    return ml_result
