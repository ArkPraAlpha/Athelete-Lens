"""Athletes, fitness tests, competition results, and longitudinal progress router."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import assert_athlete_access, get_current_user, record_audit, require_coach_or_admin
from app.db.models import Athlete, CompetitionResult, FitnessTest, SessionRecord, User
from app.db.session import get_db
from app.schemas.analytics import AthleteProgressResponse
from app.schemas.athlete import (
    AthleteCreate,
    AthleteRead,
    AthleteUpdate,
    CompetitionResultCreate,
    CompetitionResultRead,
    FitnessTestCreate,
    FitnessTestRead,
)
from app.services.analytics import build_athlete_progress

router = APIRouter(prefix="/athletes", tags=["athletes"])


@router.post("", response_model=AthleteRead, status_code=status.HTTP_201_CREATED)
def create_athlete(
    payload: AthleteCreate,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> Athlete:
    pseudonym = f"ATH-{uuid.uuid4().hex[:6].upper()}"
    athlete = Athlete(
        pseudonym_id=pseudonym,
        display_name=payload.display_name,
        sport=payload.sport,
        age_category=payload.age_category,
        training_age_years=payload.training_age_years,
        baseline_cmj_cm=payload.baseline_cmj_cm,
        baseline_date=payload.baseline_date,
        coach_id=current_user.id,
        context_metadata=payload.context_metadata,
    )
    db.add(athlete)
    db.commit()
    db.refresh(athlete)
    record_audit(db, current_user.id, "athlete.create", f"athlete:{athlete.id}")
    return athlete


@router.get("", response_model=List[AthleteRead])
def list_athletes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Athlete]:
    stmt = select(Athlete).options(
        selectinload(Athlete.fitness_tests),
        selectinload(Athlete.competitions),
    )
    if current_user.role == "coach":
        stmt = stmt.where(Athlete.coach_id == current_user.id)
    elif current_user.role == "athlete":
        stmt = stmt.where(Athlete.user_id == current_user.id)
    return list(db.scalars(stmt.order_by(Athlete.created_at.desc())).all())


@router.get("/{athlete_id}", response_model=AthleteRead)
def get_athlete(
    athlete_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Athlete:
    stmt = (
        select(Athlete)
        .where(Athlete.id == athlete_id)
        .options(selectinload(Athlete.fitness_tests), selectinload(Athlete.competitions))
    )
    athlete = db.scalar(stmt)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)
    return athlete


@router.patch("/{athlete_id}", response_model=AthleteRead)
def update_athlete(
    athlete_id: str,
    payload: AthleteUpdate,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> Athlete:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(athlete, field, val)
    db.commit()
    db.refresh(athlete)
    record_audit(db, current_user.id, "athlete.update", f"athlete:{athlete.id}")
    return athlete


@router.post("/{athlete_id}/fitness-tests", response_model=FitnessTestRead, status_code=status.HTTP_201_CREATED)
def add_fitness_test(
    athlete_id: str,
    payload: FitnessTestCreate,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> FitnessTest:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)
    ft = FitnessTest(athlete_id=athlete.id, **payload.model_dump())
    db.add(ft)
    db.commit()
    db.refresh(ft)
    record_audit(db, current_user.id, "fitness_test.create", f"fitness_test:{ft.id}")
    return ft


@router.post("/{athlete_id}/competitions", response_model=List[CompetitionResultRead], status_code=status.HTTP_201_CREATED)
async def add_competition_results(
    athlete_id: str,
    request: Request,
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> List[CompetitionResult]:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)

    created: List[CompetitionResult] = []
    ctype = request.headers.get("content-type", "")
    if "multipart/form-data" in ctype:
        form = await request.form()
        csv_file = form.get("csv_file")
        if csv_file is None:
            raise HTTPException(status_code=400, detail="Missing csv_file upload.")
        raw = (await csv_file.read()).decode("utf-8-sig")
        for row in csv.DictReader(io.StringIO(raw)):
            comp = CompetitionResult(
                athlete_id=athlete.id,
                event=row.get("event", "Unnamed Event"),
                competition_date=date.fromisoformat(row["competition_date"]),
                result_value=row.get("result_value", ""),
                level=row.get("level"),
                conditions={"surface": row.get("surface", ""), "notes": row.get("conditions", "")},
            )
            db.add(comp)
            created.append(comp)
    else:
        payload = CompetitionResultCreate.model_validate(await request.json())
        comp = CompetitionResult(athlete_id=athlete.id, **payload.model_dump())
        db.add(comp)
        created.append(comp)

    db.commit()
    for c in created:
        db.refresh(c)
    record_audit(db, current_user.id, "competition.create", f"athlete:{athlete.id}", details={"count": len(created)})
    return created


@router.get("/{athlete_id}/progress", response_model=AthleteProgressResponse)
def get_athlete_progress(
    athlete_id: str,
    metric_id: str = Query(default="cmj.height.v1"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AthleteProgressResponse:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)

    sessions = list(
        db.scalars(
            select(SessionRecord)
            .where(SessionRecord.athlete_id == athlete.id)
            .options(selectinload(SessionRecord.metrics))
        ).all()
    )

    # Gather cohort latest comparable values for exploratory SWC
    cohort_athletes = list(
        db.scalars(
            select(Athlete)
            .where(Athlete.coach_id == athlete.coach_id)
            .options(selectinload(Athlete.sessions).selectinload(SessionRecord.metrics))
        ).all()
    )
    cohort_latest: List[float] = []
    for ca in cohort_athletes:
        valid_vals = [
            float(m.value)
            for s in sorted(ca.sessions, key=lambda x: x.recorded_at)
            if s.quality_status != "not_comparable"
            for m in s.metrics
            if m.metric_id == metric_id and m.value is not None
        ]
        if valid_vals:
            cohort_latest.append(valid_vals[-1])

    return build_athlete_progress(
        athlete=athlete,
        sessions=sessions,
        metric_id=metric_id,
        cohort_latest_values=cohort_latest,
    )
