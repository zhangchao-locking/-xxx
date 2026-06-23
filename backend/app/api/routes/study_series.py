from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.series import Series
from app.models.study import Study
from app.schemas.study_worklist import SeriesItem
from app.services.us_native_registry import ensure_samples_registered, series_item_from_model

router = APIRouter(prefix="/api/studies", tags=["study-series"])


@router.get("/{study_uid}/series", response_model=list[SeriesItem])
def list_study_series(study_uid: str, db: Session = Depends(get_db)):
    ensure_samples_registered(db)
    study = (
        db.query(Study)
        .filter(Study.study_instance_uid == study_uid)
        .first()
    )
    if not study:
        raise HTTPException(status_code=404, detail="Study not found")
    series_list = db.query(Series).filter(Series.study_id == study.id).all()
    return [SeriesItem(**series_item_from_model(s, study_uid)) for s in series_list]
