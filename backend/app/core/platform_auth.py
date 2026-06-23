"""Unified auth: JWT (formal) with dev header fallback per portal."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import Header, HTTPException

from app.core.config import get_settings

Portal = Literal["clinical", "patient", "research"]


@dataclass
class PlatformClaims:
    portal: Portal
    subject: str
    role: str | None = None
    user_id: int | None = None
    patient_id: str | None = None


def _encode_token(claims: dict[str, Any]) -> str:
    import jwt

    settings = get_settings()
    secret = settings.jwt_secret_key
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {**claims, "exp": exp}
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def _decode_token(token: str) -> dict[str, Any]:
    import jwt

    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except Exception as exc:
        raise HTTPException(401, "invalid or expired token") from exc


def create_portal_token(
    portal: Portal,
    subject: str,
    role: str | None = None,
    user_id: int | None = None,
    patient_id: str | None = None,
) -> str:
    return _encode_token(
        {
            "portal": portal,
            "sub": subject,
            "role": role,
            "user_id": user_id,
            "patient_id": patient_id or (subject if portal == "patient" else None),
        }
    )


def resolve_bearer_claims(
    authorization: Annotated[str | None, Header()] = None,
) -> PlatformClaims | None:
    settings = get_settings()
    if not authorization or not authorization.lower().startswith("bearer "):
        if settings.auth_mode == "jwt_required":
            raise HTTPException(401, "Authorization Bearer required")
        return None
    raw = authorization.split(" ", 1)[1].strip()
    data = _decode_token(raw)
    portal = data.get("portal")
    if portal not in ("clinical", "patient", "research"):
        raise HTTPException(401, "invalid portal in token")
    return PlatformClaims(
        portal=portal,
        subject=str(data.get("sub", "")),
        role=data.get("role"),
        user_id=data.get("user_id"),
        patient_id=data.get("patient_id") or data.get("sub"),
    )