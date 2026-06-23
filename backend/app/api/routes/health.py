from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.platform_health import build_platform_status, build_readiness

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/health/ready")
def health_ready(db: Session = Depends(get_db)):
    return build_readiness(db)


@router.get("/api/platform/status")
def platform_status(db: Session = Depends(get_db)):
    """Clinical-friendly dependency status (no admin auth)."""
    return build_platform_status(db)
