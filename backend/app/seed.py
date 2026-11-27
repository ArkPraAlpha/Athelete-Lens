"""
Seed local development database with synthetic pilot data:
- Coach account (coach@athletelens.local / coach123)
- 2 youth athletes with context metadata, fitness tests, and competition results
- Comparable longitudinal CMJ sessions + 1 camera-angle deviation (`not_comparable`) session
- Review flags and coach actions demonstrating turnaround and non-ranking process metrics
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.auth import hash_password
from app.db.models import (
    Athlete,
    Base,
    CoachAction,
    CompetitionResult,
    ConsentRecord,
    FitnessTest,
    Flag,
    Metric,
    SessionRecord,
    User,
)
from app.db.session import SessionLocal, engine


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        coach = db.scalar(select(User).where(User.email == "coach@athletelens.local"))
        if coach is None:
            coach = User(
                email="coach@athletelens.local",
                full_name="Coach Priya Verma",
                role="coach",
                hashed_password=hash_password("coach123"),
            )
            db.add(coach)
            db.flush()

        existing_ath = db.scalar(select(Athlete).where(Athlete.pseudonym_id == "ATH-PILOT01"))
        if existing_ath is not None:
            print("Seed data already present.")
            return

        now = datetime.now(timezone.utc)

        ath1 = Athlete(
            pseudonym_id="ATH-PILOT01",
            display_name="Aarav K. (Demo)",
            sport="Track & Field (Long Jump)",
            age_category="U-17",
            training_age_years=2.5,
            baseline_cmj_cm=31.2,
            baseline_date=(now - timedelta(days=45)).date(),
            coach_id=coach.id,
            context_metadata={
                "weekly_training_sessions": 5,
                "facility": "District synthetic track",
                "note": "Synthetic demo record — not real athlete data",
            },
        )
        ath2 = Athlete(
            pseudonym_id="ATH-PILOT02",
            display_name="Meera S. (Demo)",
            sport="Volleyball",
            age_category="U-19",
            training_age_years=3.0,
            baseline_cmj_cm=28.4,
            baseline_date=(now - timedelta(days=40)).date(),
            coach_id=coach.id,
            context_metadata={
                "weekly_training_sessions": 4,
                "facility": "Indoor wooden court",
                "note": "Synthetic demo record — not real athlete data",
            },
        )
        db.add_all([ath1, ath2])
        db.flush()

        db.add_all(
            [
                ConsentRecord(
                    subject_athlete_id=ath1.id,
                    purpose="assessment",
                    scope="CMJ pilot video & longitudinal metrics",
                    guardian_verified=True,
                ),
                FitnessTest(
                    athlete_id=ath1.id,
                    test_type="CMJ Jump Mat Reference",
                    value=31.5,
                    units="cm",
                    test_date=(now - timedelta(days=45)).date(),
                    protocol="cmj_v0.1",
                    reference_device="Contact Mat",
                ),
                CompetitionResult(
                    athlete_id=ath1.id,
                    event="State U-17 Long Jump",
                    competition_date=(now - timedelta(days=20)).date(),
                    result_value="6.12 m",
                    level="State",
                    conditions={"wind": "+0.4 m/s", "surface": "synthetic"},
                ),
            ]
        )

        # Comparable longitudinal sessions for ATH-PILOT01 + 1 non-comparable (20-deg camera deviation)
        specs = [
            (45, "within_protocol", [], 31.2, 2.0, 0.0, "indoor_track"),
            (28, "within_protocol", [], 32.1, 2.0, 0.0, "indoor_track"),
            (14, "not_comparable", ["camera_mismatch:view=side_90deg,dev=20.0deg"], 35.8, 2.1, 20.0, "indoor_track"),
            (3, "within_protocol", [], 34.6, 1.9, 0.0, "indoor_track"),
        ]
        for days_ago, q_stat, reasons, cmj_val, unc, dev_deg, surface in specs:
            sess = SessionRecord(
                athlete_id=ath1.id,
                coach_id=coach.id,
                recorded_at=now - timedelta(days=days_ago),
                protocol_version="cmj_v0.1",
                status="completed",
                quality_status=q_stat,
                quality_reasons=reasons,
                capture_metadata={
                    "camera_view": "side_90deg",
                    "camera_angle_deviation_deg": dev_deg,
                    "surface": surface,
                    "probed_fps": 120.0,
                },
                session_log={
                    "surface": surface,
                    "camera_view": "side_90deg",
                    "trials_completed": 3,
                    "rest_interval_sec": 45,
                },
            )
            db.add(sess)
            db.flush()
            db.add_all(
                [
                    Metric(
                        session_id=sess.id,
                        metric_id="cmj.height.v1",
                        value=cmj_val,
                        units="cm",
                        uncertainty=unc,
                        quality_status=q_stat,
                        algorithm_version="mediapipe:pose_landmarker_heavy.task",
                        evidence_frames=[48, 108],
                    ),
                    Metric(
                        session_id=sess.id,
                        metric_id="cmj.landing.v1",
                        value=148.5,
                        units="deg",
                        uncertainty=None,
                        quality_status=q_stat,
                        algorithm_version="mediapipe:pose_landmarker_heavy.task",
                        evidence_frames=[108],
                    ),
                ]
            )
            if q_stat == "not_comparable":
                fl = Flag(
                    session_id=sess.id,
                    metric_id="cmj.height.v1",
                    rubric_id="cmj.height.v1",
                    rubric_version="1.0.0",
                    result="not_comparable",
                    reason_codes=reasons,
                    evidence_frames=[48, 108],
                    coach_cue="Camera angle deviated 20 deg from side-view protocol; re-record before comparing.",
                    status="pending",
                    created_at=now - timedelta(days=days_ago),
                )
                db.add(fl)
            elif days_ago == 28:
                fl_done = Flag(
                    session_id=sess.id,
                    metric_id="cmj.landing.v1",
                    rubric_id="cmj.landing.v1",
                    rubric_version="1.0.0",
                    result="review_indicated",
                    reason_codes=["coach_review_requested"],
                    evidence_frames=[108],
                    coach_cue="Review landing knee flexion visually on contact frame.",
                    status="reviewed",
                    created_at=now - timedelta(days=28),
                )
                db.add(fl_done)
                db.flush()
                db.add(
                    CoachAction(
                        flag_id=fl_done.id,
                        coach_id=coach.id,
                        action="accept",
                        note="Landing mechanics consistent with athlete's baseline.",
                        created_at=now - timedelta(days=28) + timedelta(hours=6),
                    )
                )

        db.commit()
        print("Seeded AthleteLens AI local demo database (coach@athletelens.local / coach123).")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
