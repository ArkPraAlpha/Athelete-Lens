"""Consent management, media retention/deletion, and audit trail router (README Sections 13 & 18)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import assert_athlete_access, get_current_user, record_audit, require_coach_or_admin
from app.core.storage import get_storage
from app.db.models import Athlete, AuditEvent, ConsentRecord, SessionRecord, User
from app.db.session import get_db

router = APIRouter(tags=["governance"])


class ConsentCreate(BaseModel):
    purpose: Literal["assessment", "research", "demo"] = "assessment"
    scope: str
    guardian_verified: bool = False


class ConsentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject_athlete_id: str
    purpose: str
    scope: str
    guardian_verified: bool
    granted_at: datetime
    withdrawn_at: Optional[datetime] = None


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_id: Optional[str] = None
    action: str
    resource: str
    timestamp: datetime
    outcome: str
    details: Dict[str, Any]


@router.get("/athletes/{athlete_id}/consents", response_model=List[ConsentRead])
def list_athlete_consents(
    athlete_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConsentRecord]:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)
    return list(
        db.scalars(
            select(ConsentRecord)
            .where(ConsentRecord.subject_athlete_id == athlete.id)
            .order_by(ConsentRecord.granted_at.desc())
        ).all()
    )


@router.post("/athletes/{athlete_id}/consents", response_model=ConsentRead, status_code=status.HTTP_201_CREATED)
def record_athlete_consent(
    athlete_id: str,
    payload: ConsentCreate,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> ConsentRecord:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)
    rec = ConsentRecord(
        subject_athlete_id=athlete.id,
        purpose=payload.purpose,
        scope=payload.scope,
        guardian_verified=payload.guardian_verified,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    record_audit(
        db,
        current_user.id,
        "consent.grant",
        f"athlete:{athlete.id}",
        details={"purpose": payload.purpose, "guardian_verified": payload.guardian_verified},
    )
    return rec


@router.post("/consents/{consent_id}/withdraw", response_model=ConsentRead)
def withdraw_consent(
    consent_id: str,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> ConsentRecord:
    rec = db.get(ConsentRecord, consent_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Consent record not found.")
    athlete = db.get(Athlete, rec.subject_athlete_id)
    if athlete:
        assert_athlete_access(current_user, athlete)
    rec.withdrawn_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    record_audit(db, current_user.id, "consent.withdraw", f"consent:{rec.id}")
    return rec


@router.delete("/athletes/{athlete_id}/media-retention")
def purge_athlete_media(
    athlete_id: str,
    include_landmarks: bool = Query(default=False),
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Delete stored raw & annotated video files for an athlete upon consent withdrawal or
    retention-period expiry, while preserving immutable audit events.
    """
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)

    storage = get_storage()
    sessions = list(db.scalars(select(SessionRecord).where(SessionRecord.athlete_id == athlete.id)).all())
    deleted_files = 0
    for sess in sessions:
        if sess.video_uri:
            if storage.delete_uri(sess.video_uri):
                deleted_files += 1
            sess.video_uri = None
        if sess.annotated_uri:
            if storage.delete_uri(sess.annotated_uri):
                deleted_files += 1
            sess.annotated_uri = None
        if include_landmarks and sess.landmarks_uri:
            if storage.delete_uri(sess.landmarks_uri):
                deleted_files += 1
            sess.landmarks_uri = None

    db.commit()
    record_audit(
        db,
        current_user.id,
        "media.retention_purge",
        f"athlete:{athlete.id}",
        details={"deleted_files": deleted_files, "include_landmarks": include_landmarks},
    )
    return {"athlete_id": athlete.id, "deleted_files": deleted_files, "status": "purged"}


@router.get("/audit-events", response_model=List[AuditEventRead])
def list_audit_events(
    limit: int = Query(default=30, ge=1, le=200),
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> List[AuditEvent]:
    stmt = select(AuditEvent).order_by(AuditEvent.timestamp.desc()).limit(limit)
    if current_user.role == "coach":
        stmt = (
            select(AuditEvent)
            .where(AuditEvent.actor_id == current_user.id)
            .order_by(AuditEvent.timestamp.desc())
            .limit(limit)
        )
    return list(db.scalars(stmt).all())
