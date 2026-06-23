"""US native 2D image sample registry — platform-local JPG/PNG, not Orthanc."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.patient import Patient
from app.models.series import SOURCE_TYPE_US_NATIVE, Series
from app.models.study import Study
from app.schemas.study_worklist import UsNativeStudyOut

logger = logging.getLogger(__name__)

MANIFEST_NAME = "manifest.json"


def samples_root() -> Path:
    return get_settings().us_native_samples_root


def manifest_path() -> Path:
    return samples_root() / MANIFEST_NAME


def load_manifest() -> dict[str, Any]:
    path = manifest_path()
    if not path.is_file():
        return {"version": 1, "samples": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("samples"), list):
            return data
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("US native manifest unreadable: %s", exc)
    return {"version": 1, "samples": []}


def resolve_image_path(rel_path: str) -> Path | None:
    root = samples_root()
    full = (root / rel_path).resolve()
    if not str(full).startswith(str(root)):
        return None
    return full if full.is_file() else None


def image_dimensions(rel_path: str) -> tuple[int | None, int | None]:
    entry_path = resolve_image_path(rel_path)
    if not entry_path:
        return None, None
    try:
        from PIL import Image

        with Image.open(entry_path) as img:
            return img.size
    except Exception:
        return None, None


def build_image_url(study_uid: str, series_uid: str) -> str:
    settings = get_settings()
    base = settings.api_public_url.rstrip("/")
    return (
        f"{base}/api/clinical/us-images/"
        f"{study_uid}/{series_uid}"
    )


def sample_to_out(entry: dict[str, Any]) -> UsNativeStudyOut | None:
    study_uid = str(entry.get("study_instance_uid") or "").strip()
    series_uid = str(entry.get("series_instance_uid") or "").strip()
    image_file = str(entry.get("image_file") or "").strip()
    if not study_uid or not series_uid or not image_file:
        return None
    if not resolve_image_path(image_file):
        return None
    w = entry.get("image_width")
    h = entry.get("image_height")
    if w is None or h is None:
        w, h = image_dimensions(image_file)
    return UsNativeStudyOut(
        study_instance_uid=study_uid,
        series_instance_uid=series_uid,
        modality="US",
        source_type=SOURCE_TYPE_US_NATIVE,
        image_url=build_image_url(study_uid, series_uid),
        image_width=int(w) if w else None,
        image_height=int(h) if h else None,
        study_description=entry.get("study_description"),
        series_description=entry.get("series_description"),
        patient_id=entry.get("patient_id"),
        patient_name=entry.get("patient_name"),
    )


def list_native_studies() -> list[UsNativeStudyOut]:
    out: list[UsNativeStudyOut] = []
    for entry in load_manifest().get("samples") or []:
        if not isinstance(entry, dict):
            continue
        row = sample_to_out(entry)
        if row:
            out.append(row)
    return out


def find_sample_entry(study_uid: str, series_uid: str) -> dict[str, Any] | None:
    for entry in load_manifest().get("samples") or []:
        if not isinstance(entry, dict):
            continue
        if (
            str(entry.get("study_instance_uid")) == study_uid
            and str(entry.get("series_instance_uid")) == series_uid
        ):
            return entry
    return None


def get_native_image_file(study_uid: str, series_uid: str) -> Path | None:
    entry = find_sample_entry(study_uid, series_uid)
    if not entry:
        return None
    rel = str(entry.get("image_file") or "").strip()
    return resolve_image_path(rel) if rel else None


def ensure_samples_registered(db: Session) -> int:
    """Upsert manifest samples into patient/study/series tables. Returns count registered."""
    registered = 0
    for entry in load_manifest().get("samples") or []:
        if not isinstance(entry, dict):
            continue
        study_uid = str(entry.get("study_instance_uid") or "").strip()
        series_uid = str(entry.get("series_instance_uid") or "").strip()
        image_file = str(entry.get("image_file") or "").strip()
        if not study_uid or not series_uid or not image_file:
            continue
        if not resolve_image_path(image_file):
            logger.debug("US sample image missing: %s", image_file)
            continue

        patient_id = str(entry.get("patient_id") or "US-DEMO-001")
        patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
        if not patient:
            patient = Patient(
                patient_id=patient_id,
                patient_name=entry.get("patient_name"),
                sex=entry.get("patient_sex"),
                birth_date=entry.get("birth_date"),
            )
            db.add(patient)
            db.flush()
        else:
            if entry.get("patient_name"):
                patient.patient_name = entry["patient_name"]

        study = db.query(Study).filter(Study.study_instance_uid == study_uid).first()
        if not study:
            study = Study(
                study_instance_uid=study_uid,
                patient_id=patient.id,
                accession_number=entry.get("accession_number"),
                study_date=entry.get("study_date"),
                study_description=entry.get("study_description"),
                modalities="US",
            )
            db.add(study)
            db.flush()
        else:
            study.study_description = entry.get("study_description") or study.study_description
            study.modalities = "US"

        w = entry.get("image_width")
        h = entry.get("image_height")
        if w is None or h is None:
            w, h = image_dimensions(image_file)

        series = db.query(Series).filter(Series.series_instance_uid == series_uid).first()
        if not series:
            series = Series(
                series_instance_uid=series_uid,
                study_id=study.id,
                series_description=entry.get("series_description"),
                modality="US",
                instance_count=1,
                source_type=SOURCE_TYPE_US_NATIVE,
                native_image_path=image_file,
                image_width=int(w) if w else None,
                image_height=int(h) if h else None,
            )
            db.add(series)
            registered += 1
        else:
            series.study_id = study.id
            series.modality = "US"
            series.source_type = SOURCE_TYPE_US_NATIVE
            series.native_image_path = image_file
            series.image_width = int(w) if w else series.image_width
            series.image_height = int(h) if h else series.image_height
            series.instance_count = max(series.instance_count, 1)
            if entry.get("series_description"):
                series.series_description = entry["series_description"]
            registered += 1

    db.commit()
    return registered


def series_item_from_model(series: Series, study_uid: str | None = None) -> dict[str, Any]:
    uid = study_uid or (series.study.study_instance_uid if series.study else "")
    base = {
        "id": series.id,
        "series_instance_uid": series.series_instance_uid,
        "series_description": series.series_description,
        "modality": series.modality,
        "instance_count": series.instance_count,
        "source_type": series.source_type,
        "image_url": None,
        "image_width": series.image_width,
        "image_height": series.image_height,
    }
    if series.source_type == SOURCE_TYPE_US_NATIVE and series.native_image_path and uid:
        base["image_url"] = build_image_url(uid, series.series_instance_uid)
    return base
