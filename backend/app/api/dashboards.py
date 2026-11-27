"""Cohort descriptive view, non-ranking coach-process dashboard, and alerts router."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, require_coach_or_admin
from app.db.models import Athlete, Flag, SessionRecord, User
from app.db.session import get_db
from app.schemas.analytics import AlertItem, CoachProcessDashboardResponse, CohortDashboardResponse
from app.services.analytics import build_alerts, build_coach_process_dashboard, build_cohort_dashboard

router = APIRouter(tags=["dashboards-and-alerts"])


def _scoped_data(current_user: User, db: Session):
    ath_stmt = select(Athlete).options(
        selectinload(Athlete.sessions).selectinload(SessionRecord.metrics),
        selectinload(Athlete.sessions).selectinload(SessionRecord.flags).selectinload(Flag.actions),
    )
    if current_user.role == "coach":
        ath_stmt = ath_stmt.where(Athlete.coach_id == current_user.id)
    athletes = list(db.scalars(ath_stmt).all())
    sessions = [s for a in athletes for s in a.sessions]
    flags = [f for s in sessions for f in s.flags]
    return athletes, sessions, flags


@router.get("/dashboard/cohort", response_model=CohortDashboardResponse)
def get_cohort_dashboard(
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> CohortDashboardResponse:
    athletes, _, _ = _scoped_data(current_user, db)
    return build_cohort_dashboard(athletes)


@router.get("/dashboard/coach-process", response_model=CoachProcessDashboardResponse)
def get_coach_process_dashboard(
    period_days: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> CoachProcessDashboardResponse:
    athletes, sessions, flags = _scoped_data(current_user, db)
    return build_coach_process_dashboard(athletes, sessions, flags, period_days=period_days)


@router.get("/alerts", response_model=List[AlertItem])
def get_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AlertItem]:
    athletes, sessions, flags = _scoped_data(current_user, db)
    return build_alerts(athletes, sessions, flags)
