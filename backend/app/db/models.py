"""SQLAlchemy 2.0 ORM models matching all 12 entities in README Section 13."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # athlete | coach | admin
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Athlete(Base):
    __tablename__ = "athletes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pseudonym_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sport: Mapped[str] = mapped_column(String(128), nullable=False)
    age_category: Mapped[str] = mapped_column(String(64), nullable=False)
    training_age_years: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    baseline_cmj_cm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    baseline_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    coach_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    context_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    sessions: Mapped[List["SessionRecord"]] = relationship(back_populates="athlete", cascade="all, delete-orphan")
    fitness_tests: Mapped[List["FitnessTest"]] = relationship(back_populates="athlete", cascade="all, delete-orphan")
    competitions: Mapped[List["CompetitionResult"]] = relationship(back_populates="athlete", cascade="all, delete-orphan")
    consents: Mapped[List["ConsentRecord"]] = relationship(back_populates="athlete", cascade="all, delete-orphan")


class SessionRecord(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    athlete_id: Mapped[str] = mapped_column(String(36), ForeignKey("athletes.id"), index=True, nullable=False)
    coach_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    movement: Mapped[str] = mapped_column(String(64), default="countermovement_jump", nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(32), default="cmj_v0.1", nullable=False)
    video_uri: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    annotated_uri: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    landmarks_uri: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)  # queued|processing|completed|failed
    quality_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    quality_reasons: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    capture_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    session_log: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    athlete: Mapped["Athlete"] = relationship(back_populates="sessions")
    metrics: Mapped[List["Metric"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    flags: Mapped[List["Flag"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    reports: Mapped[List["Report"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class FitnessTest(Base):
    __tablename__ = "fitness_tests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    athlete_id: Mapped[str] = mapped_column(String(36), ForeignKey("athletes.id"), index=True, nullable=False)
    test_type: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    units: Mapped[str] = mapped_column(String(32), nullable=False)
    test_date: Mapped[date] = mapped_column(Date, nullable=False)
    protocol: Mapped[str] = mapped_column(String(128), nullable=False)
    reference_device: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    athlete: Mapped["Athlete"] = relationship(back_populates="fitness_tests")


class CompetitionResult(Base):
    __tablename__ = "competition_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    athlete_id: Mapped[str] = mapped_column(String(36), ForeignKey("athletes.id"), index=True, nullable=False)
    event: Mapped[str] = mapped_column(String(255), nullable=False)
    competition_date: Mapped[date] = mapped_column(Date, nullable=False)
    result_value: Mapped[str] = mapped_column(String(128), nullable=False)
    level: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    conditions: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    athlete: Mapped["Athlete"] = relationship(back_populates="competitions")


class Metric(Base):
    __tablename__ = "metrics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    metric_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    units: Mapped[str] = mapped_column(String(32), nullable=False)
    uncertainty: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_status: Mapped[str] = mapped_column(String(32), nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_frames: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)

    session: Mapped["SessionRecord"] = relationship(back_populates="metrics")


class Rubric(Base):
    __tablename__ = "rubrics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    definition: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    population: Mapped[str] = mapped_column(String(255), nullable=False)
    reviewer: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class Flag(Base):
    __tablename__ = "flags"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    metric_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rubric_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_codes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    evidence_frames: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    coach_cue: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending|reviewed|rerecord_requested
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    session: Mapped["SessionRecord"] = relationship(back_populates="flags")
    actions: Mapped[List["CoachAction"]] = relationship(back_populates="flag", cascade="all, delete-orphan")


class CoachAction(Base):
    __tablename__ = "coach_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    flag_id: Mapped[str] = mapped_column(String(36), ForeignKey("flags.id"), index=True, nullable=False)
    coach_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)  # accept | override | dismiss | request_rerecord
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    flag: Mapped["Flag"] = relationship(back_populates="actions")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id"), index=True, nullable=False)
    content: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)  # verified | template_fallback
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    session: Mapped["SessionRecord"] = relationship(back_populates="reports")


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    subject_athlete_id: Mapped[str] = mapped_column(String(36), ForeignKey("athletes.id"), index=True, nullable=False)
    purpose: Mapped[str] = mapped_column(String(64), nullable=False)  # assessment | research | demo
    scope: Mapped[str] = mapped_column(String(255), nullable=False)
    guardian_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    athlete: Mapped["Athlete"] = relationship(back_populates="consents")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource: Mapped[str] = mapped_column(String(128), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
