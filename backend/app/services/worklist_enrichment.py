"""Aggregate worklist display fields from DB (Orthanc-synced DICOM tags + platform tasks/reports)."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime

from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.models.annotation_set import AnnotationSet
from app.models.report_document import ReportDocument
from app.models.series import Series
from app.models.study import Study
from app.models.task import Task


_ANON_NAME_TOKENS = frozenset({"ANONYMOUS", "UNKNOWN", "N/A", "NA", ""})


def format_dicom_patient_name(raw: str | None) -> str | None:
    """DICOM PN: Family^Given^Middle -> display; keep original if no caret."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if "^" in s:
        parts = [p.strip() for p in s.split("^") if p.strip()]
        if not parts:
            return s
        return " ".join(parts)
    return s


def is_anonymous_birth_date(raw: str | None) -> bool:
    if raw is None:
        return True
    s = str(raw).strip().upper()
    if not s:
        return True
    if s in _ANON_NAME_TOKENS or "ANONYMOUS" in s:
        return True
    digits = re.sub(r"\D", "", s)[:8]
    return len(digits) != 8


def _parse_yyyymmdd(raw: str | None) -> datetime | None:
    if not raw or is_anonymous_birth_date(raw):
        return None
    d = re.sub(r"\D", "", str(raw))[:8]
    if len(d) != 8:
        return None
    try:
        return datetime(int(d[0:4]), int(d[4:6]), int(d[6:8]))
    except ValueError:
        return None


def compute_age_display(birth_date: str | None, study_date: str | None) -> str | None:
    """Whole years at study date; None if not computable (no fabrication)."""
    birth = _parse_yyyymmdd(birth_date)
    exam = _parse_yyyymmdd(study_date)
    if not birth or not exam:
        return None
    age = exam.year - birth.year
    if (exam.month, exam.day) < (birth.month, birth.day):
        age -= 1
    if age < 0 or age > 130:
        return None
    return f"{age}岁"


def map_patient_sex(raw: str | None) -> str:
    if not raw:
        return "未知"
    v = str(raw).strip().upper()
    if v in ("M", "男"):
        return "男"
    if v in ("F", "女"):
        return "女"
    if v in ("O", "其他"):
        return "其他"
    return "未知"


def format_exam_datetime(study_date: str | None, study_time: str | None = None) -> str | None:
    """DICOM StudyDate YYYYMMDD, StudyTime HHMMSS[.frac] -> readable."""
    if not study_date:
        return None
    d = re.sub(r"\D", "", study_date)[:8]
    if len(d) != 8:
        return study_date
    date_part = f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
    if not study_time:
        return date_part
    t = re.sub(r"[^\d.]", "", study_time)
    if len(t) >= 6:
        time_part = f"{t[0:2]}:{t[2:4]}:{t[4:6]}"
        return f"{date_part} {time_part}"
    return date_part


def parse_modalities(modalities: str | None, series_modalities: list[str]) -> tuple[str, str | None]:
    """Return (primary_modality, modalities_display)."""
    mods: set[str] = set()
    for m in series_modalities:
        if m:
            mods.add(m.upper())
    if modalities:
        for part in re.split(r"[,/\\;]", modalities):
            p = part.strip().upper()
            if p:
                mods.add(p)
    if "CT" in mods:
        primary = "CT"
    elif "MR" in mods or "MRI" in mods:
        primary = "MR"
    elif mods:
        primary = sorted(mods)[0]
    else:
        primary = "—"
    display = ",".join(sorted(mods)) if mods else None
    return primary, display


def derive_ai_status(
  latest_task: Task | None,
  has_annotation: bool,
  has_seg: bool,
) -> str:
    if latest_task:
        st = (latest_task.status or "").lower()
        if st == "running":
            return "运行中"
        if st == "failed":
            return "失败"
        if st == "completed":
            if has_seg and has_annotation:
                return "已完成(有SEG/标注)"
            if has_seg:
                return "已完成(有SEG)"
            if has_annotation:
                return "已完成(有标注)"
            return "已完成"
        if st == "pending":
            return "排队中"
    if has_annotation or has_seg:
        return "有标注"
    return "未发起"


def derive_report_status(latest_report: ReportDocument | None) -> str:
    if not latest_report:
        return "无报告"
    st = (latest_report.status or "").lower()
    mapping = {
        "draft": "草稿",
        "submitted": "已提交",
        "reviewed": "已审核",
        "approved": "已审核",
        "final": "已完成",
        "archived": "已归档",
    }
    return mapping.get(st, latest_report.status or "草稿")


def derive_archive_status(study_in_orthanc: bool, report: ReportDocument | None) -> str:
    """Honest: no full PACS archive — Orthanc presence + report archived_at."""
    if report and report.archived_at:
        return "报告已归档"
    if study_in_orthanc:
        return "Orthanc在线"
    return "未同步"


def task_has_dicom_seg(task: Task | None) -> bool:
    if not task or not task.result_json:
        return False
    try:
        data = json.loads(task.result_json)
    except json.JSONDecodeError:
        return False
    metrics = data.get("metrics") or {}
    if metrics.get("dicom_seg_uploaded") is True:
        return True
    if data.get("dicom_seg"):
        return True
    mask = data.get("mask")
    if isinstance(mask, dict) and mask.get("dicom_seg"):
        return True
    return False


def load_worklist_aggregates(db: Session, study_uids: list[str]) -> dict:
    """Bulk load counts and latest task/report per study_instance_uid."""
    if not study_uids:
        return {}

    series_counts = dict(
        db.query(Series.study_id, func.count(Series.id))
        .join(Study, Study.id == Series.study_id)
        .filter(Study.study_instance_uid.in_(study_uids))
        .group_by(Series.study_id)
        .all()
    )

    study_id_by_uid = {
        s.study_instance_uid: s.id
        for s in db.query(Study).filter(Study.study_instance_uid.in_(study_uids)).all()
    }

    ann_counts = dict(
        db.query(AnnotationSet.study_instance_uid, func.count(AnnotationSet.id))
        .filter(AnnotationSet.study_instance_uid.in_(study_uids))
        .group_by(AnnotationSet.study_instance_uid)
        .all()
    )

    tasks = (
        db.query(Task)
        .filter(
            Task.study_instance_uid.in_(study_uids),
            Task.task_type == "segmentation",
        )
        .order_by(desc(Task.id))
        .all()
    )
    latest_task_by_uid: dict[str, Task] = {}
    for t in tasks:
        uid = t.study_instance_uid
        if uid and uid not in latest_task_by_uid:
            latest_task_by_uid[uid] = t

    reports = (
        db.query(ReportDocument)
        .filter(ReportDocument.study_instance_uid.in_(study_uids))
        .order_by(desc(ReportDocument.updated_at))
        .all()
    )
    latest_report_by_uid: dict[str, ReportDocument] = {}
    for r in reports:
        if r.study_instance_uid not in latest_report_by_uid:
            latest_report_by_uid[r.study_instance_uid] = r

    series_mods: dict[int, list[str]] = defaultdict(list)
    for sid, mod in (
        db.query(Series.study_id, Series.modality)
        .join(Study, Study.id == Series.study_id)
        .filter(Study.study_instance_uid.in_(study_uids))
        .all()
    ):
        if mod:
            series_mods[sid].append(mod)

    return {
        "study_id_by_uid": study_id_by_uid,
        "series_counts": series_counts,
        "series_mods": series_mods,
        "ann_counts": ann_counts,
        "latest_task_by_uid": latest_task_by_uid,
        "latest_report_by_uid": latest_report_by_uid,
    }