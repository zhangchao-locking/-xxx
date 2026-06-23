"""Anonymization adapter for research exports. Full pipeline can replace apply_policy."""

import hashlib
import json
from typing import Any


def pseudonymize_patient_id(patient_id: str, salt: str = "medimg-research") -> str:
    h = hashlib.sha256(f"{salt}:{patient_id}".encode()).hexdigest()[:16]
    return f"SUBJ-{h}"


def anonymize_study_row(study_uid: str, patient_id: str | None, patient_name: str | None) -> dict[str, Any]:
    return {
        "study_instance_uid": study_uid,
        "patient_id_research": pseudonymize_patient_id(patient_id or study_uid),
        "patient_name": None,
        "direct_identifiers_removed": True,
    }


def anonymize_metrics(metrics: dict | None) -> dict | None:
    if not metrics:
        return None
    allowed = {"volume_mm3", "max_diameter_mm", "mean_hu", "model_type", "source"}
    return {k: v for k, v in metrics.items() if k in allowed}


def build_member_anonymized_payload(
    study_uid: str,
    patient_id: str | None,
    annotation_metrics: list[dict],
    ai_metrics: list[dict],
    *,
    modality: str | None = None,
    outcome_label: int | None = None,
    label_status: str = "unavailable",
    platform_proxies: dict[str, Any] | None = None,
) -> dict:
    payload: dict[str, Any] = {
        "schema": "medimg.research.anonymized.v1",
        "study_ref": anonymize_study_row(study_uid, patient_id, None),
        "annotation_metrics": [anonymize_metrics(m) for m in annotation_metrics],
        "ai_metrics": [anonymize_metrics(m) for m in ai_metrics],
        "clinical_only_excluded": ["patient_name", "content_html", "accession_number"],
    }
    if modality:
        payload["modality"] = modality
        payload["primary_modality"] = modality
    if outcome_label is not None:
        payload["outcome_label"] = int(outcome_label)
        payload["label_status"] = "provided"
    else:
        payload["label_status"] = label_status
    if platform_proxies:
        payload["platform_proxies"] = platform_proxies
    return payload


def dumps_payload(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False)