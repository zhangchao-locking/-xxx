"""Dev/login token issuance for three portals (formal JWT layer)."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clinical_auth import _resolve_user as resolve_clinical
from app.core.database import get_db
from app.core.platform_auth import create_portal_token
from app.core.research_auth import _resolve as resolve_research
from app.models.patient import Patient

router = APIRouter(prefix="/api/auth", tags=["auth"])


class ClinicalLogin(BaseModel):
    username: str
    role: str | None = None


class PatientLogin(BaseModel):
    patient_id: str


class ResearchLogin(BaseModel):
    username: str
    role: str | None = None


@router.post("/clinical/token")
def clinical_token(body: ClinicalLogin, db: Session = Depends(get_db)):
    user = resolve_clinical(db, body.username)
    role = body.role or user.role or "radiologist"
    token = create_portal_token("clinical", user.username, role=role, user_id=user.id)
    return {"access_token": token, "token_type": "bearer", "portal": "clinical", "role": role}


@router.post("/patient/token")
def patient_token(body: PatientLogin, db: Session = Depends(get_db)):
    row = db.scalars(select(Patient).where(Patient.patient_id == body.patient_id.strip())).first()
    if not row:
        raise HTTPException(404, "patient not found")
    token = create_portal_token("patient", row.patient_id, patient_id=row.patient_id)
    return {"access_token": token, "token_type": "bearer", "portal": "patient"}


@router.post("/research/token")
def research_token(body: ResearchLogin, db: Session = Depends(get_db)):
    user = resolve_research(db, body.username)
    role = body.role or user.role or "researcher"
    token = create_portal_token("research", user.username, role=role, user_id=user.id)
    return {"access_token": token, "token_type": "bearer", "portal": "research", "role": role}