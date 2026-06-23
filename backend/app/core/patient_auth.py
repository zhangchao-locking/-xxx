"""Patient portal auth: X-Patient-Id (+ optional token placeholder for future SSO)."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.platform_auth import PlatformClaims, resolve_bearer_claims
from app.core.database import get_db
from app.models.patient import Patient


@dataclass
class PatientPrincipal:
    patient_id: str
    patient_name: str | None
    internal_id: int


def get_patient_principal(
    db: Session = Depends(get_db),
    claims: PlatformClaims | None = Depends(resolve_bearer_claims),
    x_patient_id: Annotated[str | None, Header(alias="X-Patient-Id")] = None,
    x_patient_token: Annotated[str | None, Header(alias="X-Patient-Token")] = None,
) -> PatientPrincipal:
    settings = get_settings()
    _ = x_patient_token

    if claims:
        if claims.portal != "patient":
            raise HTTPException(403, "token portal mismatch")
        pid = (claims.patient_id or claims.subject).strip()
        row = db.scalars(select(Patient).where(Patient.patient_id == pid)).first()
        if not row:
            raise HTTPException(404, "患者不存在")
        return PatientPrincipal(patient_id=row.patient_id, patient_name=row.patient_name, internal_id=row.id)

    if settings.auth_mode == "jwt_required":
        raise HTTPException(401, "Bearer token required")

    if not x_patient_id or not x_patient_id.strip():
        if settings.patient_auth_required:
            raise HTTPException(401, "X-Patient-Id required")
        raise HTTPException(401, "请先登录（提供患者 ID）")

    pid = x_patient_id.strip()
    row = db.scalars(select(Patient).where(Patient.patient_id == pid)).first()
    if not row:
        raise HTTPException(404, "患者不存在")
    return PatientPrincipal(patient_id=row.patient_id, patient_name=row.patient_name, internal_id=row.id)