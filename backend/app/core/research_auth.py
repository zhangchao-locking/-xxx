"""Research portal auth: X-Research-User + X-Research-Role (independent from clinical/patient)."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.platform_auth import PlatformClaims, resolve_bearer_claims
from app.core.database import get_db
from app.models.research_user import ResearchUser

ROLE_ORDER = {"viewer": 0, "researcher": 1, "lead": 2, "admin": 3}

DEFAULT_USERS = {
    "researcher": ("Researcher", "researcher"),
    "lead": ("Project Lead", "lead"),
    "admin": ("Research Admin", "admin"),
}


@dataclass
class ResearchPrincipal:
    user_id: int
    username: str
    role: str


def ensure_dev_users(db: Session) -> None:
    for username, (display, role) in DEFAULT_USERS.items():
        row = db.scalars(select(ResearchUser).where(ResearchUser.username == username)).first()
        if not row:
            db.add(ResearchUser(username=username, display_name=display, role=role))
    db.commit()


def _resolve(db: Session, username: str) -> ResearchUser:
    row = db.scalars(select(ResearchUser).where(ResearchUser.username == username)).first()
    if not row:
        ensure_dev_users(db)
        row = db.scalars(select(ResearchUser).where(ResearchUser.username == username)).first()
    if not row:
        raise HTTPException(401, "unknown research user")
    return row


def get_research_principal(
    db: Session = Depends(get_db),
    claims: PlatformClaims | None = Depends(resolve_bearer_claims),
    x_research_user: Annotated[str | None, Header(alias="X-Research-User")] = None,
    x_research_role: Annotated[str | None, Header(alias="X-Research-Role")] = None,
) -> ResearchPrincipal:
    settings = get_settings()
    if claims:
        if claims.portal != "research":
            raise HTTPException(403, "token portal mismatch")
        user = _resolve(db, claims.subject)
        role = claims.role or user.role or "researcher"
        return ResearchPrincipal(user_id=user.id, username=user.username, role=role)

    if settings.auth_mode == "jwt_required":
        raise HTTPException(401, "Bearer token required")

    if not settings.research_auth_required and not x_research_user:
        username = "researcher"
    elif not x_research_user:
        raise HTTPException(401, "X-Research-User required")
    else:
        username = x_research_user.strip()
    user = _resolve(db, username)
    role = x_research_role or user.role or "researcher"
    return ResearchPrincipal(user_id=user.id, username=user.username, role=role)


def require_research_role(min_role: str):
    def _dep(p: ResearchPrincipal = Depends(get_research_principal)) -> ResearchPrincipal:
        if ROLE_ORDER.get(p.role, -1) < ROLE_ORDER.get(min_role, 99):
            raise HTTPException(403, f"role {p.role} insufficient")
        return p

    return _dep