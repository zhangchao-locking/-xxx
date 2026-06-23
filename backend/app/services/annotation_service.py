import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.annotation_set import AnnotationSet
from app.models.annotation_version import AnnotationVersion
from app.schemas.clinical import AnnotationSetCreate, AnnotationVersionCreate, AnnotationVersionUpdate


def _loads(s: str | None, default=None):
    if not s:
        return default if default is not None else {}
    return json.loads(s)


def list_sets(
    db: Session,
    study_instance_uid: str,
    series_instance_uid: str | None = None,
) -> list[AnnotationSet]:
    q = select(AnnotationSet).where(AnnotationSet.study_instance_uid == study_instance_uid)
    if series_instance_uid:
        q = q.where(AnnotationSet.series_instance_uid == series_instance_uid)
    return list(db.scalars(q.order_by(AnnotationSet.id.desc())).all())


def get_active_annotation_bundle(
    db: Session,
    study_instance_uid: str,
    series_instance_uid: str | None = None,
) -> dict:
    """Latest active version per set for OHIF adapter layer."""
    sets = list_sets(db, study_instance_uid, series_instance_uid)
    bundle = {
        "schema": "medimg.annotation.bundle.v1",
        "study_instance_uid": study_instance_uid,
        "series_instance_uid": series_instance_uid,
        "sets": [],
    }
    for s in sets:
        versions = list_versions(db, s.id)
        active = next((v for v in versions if v.status == "active"), versions[0] if versions else None)
        if not active:
            continue
        bundle["sets"].append(
            {
                "annotation_set_id": s.id,
                "name": s.name,
                "series_instance_uid": s.series_instance_uid,
                "version": version_to_dict(active),
            }
        )
    return bundle


def latest_version_number(db: Session, set_id: int) -> int:
    n = db.scalar(
        select(func.max(AnnotationVersion.version_number)).where(
            AnnotationVersion.annotation_set_id == set_id
        )
    )
    return int(n or 0)


def create_set(db: Session, body: AnnotationSetCreate) -> AnnotationSet:
    row = AnnotationSet(
        study_instance_uid=body.study_instance_uid,
        series_instance_uid=body.series_instance_uid,
        name=body.name or "默认标注集",
        created_by_user_id=body.created_by_user_id,
        status="active",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_set(db: Session, set_id: int) -> AnnotationSet | None:
    return db.get(AnnotationSet, set_id)


def list_versions(db: Session, set_id: int) -> list[AnnotationVersion]:
    q = select(AnnotationVersion).where(AnnotationVersion.annotation_set_id == set_id)
    return list(db.scalars(q.order_by(AnnotationVersion.version_number.desc())).all())


def create_version(db: Session, set_id: int, body: AnnotationVersionCreate) -> AnnotationVersion:
    s = get_set(db, set_id)
    if not s:
        raise ValueError("annotation set not found")
    next_v = latest_version_number(db, set_id) + 1
    row = AnnotationVersion(
        annotation_set_id=set_id,
        version_number=next_v,
        source=body.source,
        status=body.status,
        payload_json=json.dumps(body.payload, ensure_ascii=False),
        metrics_json=json.dumps(body.metrics, ensure_ascii=False) if body.metrics else None,
        created_by_user_id=body.created_by_user_id,
        change_note=body.change_note,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def update_version(db: Session, version_id: int, body: AnnotationVersionUpdate) -> AnnotationVersion:
    row = db.get(AnnotationVersion, version_id)
    if not row:
        raise ValueError("version not found")
    if body.payload is not None:
        row.payload_json = json.dumps(body.payload, ensure_ascii=False)
    if body.metrics is not None:
        row.metrics_json = json.dumps(body.metrics, ensure_ascii=False)
    if body.status is not None:
        row.status = body.status
    if body.change_note is not None:
        row.change_note = body.change_note
    if body.source is not None:
        row.source = body.source
    db.commit()
    db.refresh(row)
    return row


def version_to_dict(v: AnnotationVersion) -> dict:
    return {
        "id": v.id,
        "annotation_set_id": v.annotation_set_id,
        "version_number": v.version_number,
        "source": v.source,
        "status": v.status,
        "payload": _loads(v.payload_json),
        "metrics": _loads(v.metrics_json, None),
        "created_by_user_id": v.created_by_user_id,
        "created_at": v.created_at,
        "change_note": v.change_note,
    }