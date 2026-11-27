"""Flags, coach review actions, and versioned rubrics router."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from assessment.engine import RubricEngine
from app.api.deps import assert_session_access, get_current_user, record_audit, require_coach_or_admin
from app.db.models import Athlete, CoachAction, Flag, SessionRecord, User
from app.db.session import get_db
from app.schemas.session import CoachActionCreate, CoachActionRead, FlagRead

router = APIRouter(tags=["flags-and-rubrics"])


@router.get("/flags", response_model=List[FlagRead])
def list_flags(
    status_filter: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Flag]:
    stmt = select(Flag).options(selectinload(Flag.actions))
    if status_filter:
        stmt = stmt.where(Flag.status == status_filter)
    if current_user.role == "coach":
        sess_ids = [
            s.id for s in db.scalars(select(SessionRecord).where(SessionRecord.coach_id == current_user.id)).all()
        ]
        stmt = stmt.where(Flag.session_id.in_(sess_ids or ["__none__"]))
    return list(db.scalars(stmt.order_by(Flag.created_at.desc())).all())


@router.post("/flags/{flag_id}/action", response_model=CoachActionRead, status_code=status.HTTP_201_CREATED)
def record_coach_action(
    flag_id: str,
    payload: CoachActionCreate,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> CoachAction:
    flag = db.get(Flag, flag_id)
    if not flag:
        raise HTTPException(status_code=404, detail="Flag not found.")
    sess = db.get(SessionRecord, flag.session_id)
    athlete = db.get(Athlete, sess.athlete_id) if sess else None
    if not sess or not athlete:
        raise HTTPException(status_code=404, detail="Associated session not found.")
    assert_session_access(current_user, sess, athlete)

    action = CoachAction(
        flag_id=flag.id,
        coach_id=current_user.id,
        action=payload.action,
        note=payload.note,
    )
    flag.status = "rerecord_requested" if payload.action == "request_rerecord" else "reviewed"
    db.add(action)
    db.commit()
    db.refresh(action)
    record_audit(
        db,
        current_user.id,
        f"flag.{payload.action}",
        f"flag:{flag.id}",
        details={"session_id": sess.id, "rubric_id": flag.rubric_id},
    )
    return action


@router.get("/rubrics", response_model=List[Dict[str, Any]])
def list_rubrics(current_user: User = Depends(get_current_user)) -> List[Dict[str, Any]]:
    engine = RubricEngine()
    return [
        {
            "rule_id": r.rule_id,
            "version": r.version,
            "sport": r.sport,
            "movement": r.movement,
            "phase": r.phase,
            "required_view": r.required_view,
            "metric_name": r.metric_name,
            "units": r.units,
            "status": r.status,
            "reference_source": r.reference_source,
            "reference_population": r.reference_population,
            "reviewed_by": r.reviewed_by,
            "is_evaluable_for_judgement": r.is_evaluable_for_judgement,
            "tolerance": {
                "lower": r.tolerance_lower,
                "upper": r.tolerance_upper,
                "measurement_uncertainty": r.measurement_uncertainty,
            },
            "quality_gate": r.quality_gate,
            "coach_cue": r.coach_cue,
        }
        for r in engine.list_rubrics()
    ]
