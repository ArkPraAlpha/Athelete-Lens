"""Shared FastAPI dependencies: DB session, JWT user, RBAC scoping, and audit logging."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.auth import decode_access_token
from app.db.models import Athlete, AuditEvent, SessionRecord, User
from app.db.session import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.get(User, str(payload["sub"]))
    if not user or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or unknown user.")
    return user


def require_coach_or_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in {"coach", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Coach or admin role required.")
    return user


def assert_athlete_access(user: User, athlete: Athlete) -> None:
    if user.role == "admin":
        return
    if user.role == "coach" and athlete.coach_id == user.id:
        return
    if user.role == "athlete" and athlete.user_id == user.id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access outside role scope.")


def assert_session_access(user: User, session_record: SessionRecord, athlete: Athlete) -> None:
    if user.role == "admin":
        return
    if user.role == "coach" and (session_record.coach_id == user.id or athlete.coach_id == user.id):
        return
    if user.role == "athlete" and athlete.user_id == user.id:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Session access outside role scope.")


def record_audit(
    db: Session,
    actor_id: Optional[str],
    action: str,
    resource: str,
    outcome: str = "success",
    details: Optional[Dict[str, Any]] = None,
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor_id,
            action=action,
            resource=resource,
            outcome=outcome,
            details=details or {},
        )
    )
    db.commit()
