"""Minimal clinical API auth: header X-Clinical-User + X-Clinical-Role."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.platform_auth import PlatformClaims, resolve_bearer_claims
from app.core.database import get_db
from app.models.clinical_user import ClinicalUser

ROLE_ORDER = {"viewer": 0, "radiologist": 1, "reviewer": 2, "admin": 3}

DEFAULT_DEV_USERS = {
    "demo": ("demo", "radiologist"),
    "reviewer": ("reviewer", "reviewer"),
    "admin": ("admin", "admin"),
}


@dataclass
class ClinicalPrincipal:
    user_id: int
    username: str
    role: str


def ensure_dev_users(db: Session) -> None:
    from sqlalchemy import select

    for username, (display, role) in DEFAULT_DEV_USERS.items():
        row = db.scalars(select(ClinicalUser).where(ClinicalUser.username == username)).first()
        if not row:
            db.add(ClinicalUser(username=username, display_name=display, role=role))
    db.commit()


def _resolve_user(db: Session, username: str) -> ClinicalUser:
    from sqlalchemy import select

    row = db.scalars(select(ClinicalUser).where(ClinicalUser.username == username)).first()
    if not row:
        ensure_dev_users(db)
        row = db.scalars(select(ClinicalUser).where(ClinicalUser.username == username)).first()
    if not row:
        raise HTTPException(401, "unknown clinical user")
    return row


def get_clinical_principal(
    db: Session = Depends(get_db),
    claims: PlatformClaims | None = Depends(resolve_bearer_claims),
    x_clinical_user: Annotated[str | None, Header(alias="X-Clinical-User")] = None,
    x_clinical_role: Annotated[str | None, Header(alias="X-Clinical-Role")] = None,
) -> ClinicalPrincipal:
    settings = get_settings()
    if claims:
        if claims.portal != "clinical":
            raise HTTPException(403, "token portal mismatch")
        user = _resolve_user(db, claims.subject)
        role = claims.role or user.role or "radiologist"
        return ClinicalPrincipal(user_id=user.id, username=user.username, role=role)

    if settings.auth_mode == "jwt_required":
        raise HTTPException(401, "Bearer token required")

    if not settings.clinical_auth_required:
        username = x_clinical_user or "demo"
        user = _resolve_user(db, username)
        role = x_clinical_role or user.role or "radiologist"
        return ClinicalPrincipal(user_id=user.id, username=user.username, role=role)

    if not x_clinical_user:
        raise HTTPException(401, "X-Clinical-User required")
    user = _resolve_user(db, x_clinical_user)
    role = x_clinical_role or user.role or "radiologist"
    return ClinicalPrincipal(user_id=user.id, username=user.username, role=role)


def require_role(min_role: str):
    def _dep(principal: ClinicalPrincipal = Depends(get_clinical_principal)) -> ClinicalPrincipal:
        if ROLE_ORDER.get(principal.role, -1) < ROLE_ORDER.get(min_role, 99):
            raise HTTPException(403, f"role {principal.role} cannot perform this action")
        return principal

    return _dep