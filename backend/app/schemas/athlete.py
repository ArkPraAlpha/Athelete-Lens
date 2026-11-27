"""Athlete, fitness test, and competition schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AthleteCreate(BaseModel):
    display_name: str = Field(..., min_length=2, max_length=255)
    sport: str = Field(..., min_length=2, max_length=128)
    age_category: str = Field(..., min_length=2, max_length=64)
    training_age_years: Optional[float] = Field(None, ge=0, le=50)
    baseline_cmj_cm: Optional[float] = Field(None, ge=0, le=150)
    baseline_date: Optional[date] = None
    context_metadata: Dict[str, Any] = Field(default_factory=dict)


class AthleteUpdate(BaseModel):
    display_name: Optional[str] = None
    sport: Optional[str] = None
    age_category: Optional[str] = None
    training_age_years: Optional[float] = Field(None, ge=0, le=50)
    baseline_cmj_cm: Optional[float] = Field(None, ge=0, le=150)
    baseline_date: Optional[date] = None
    context_metadata: Optional[Dict[str, Any]] = None


class FitnessTestCreate(BaseModel):
    test_type: str = Field(..., min_length=2, max_length=128)
    value: float
    units: str = Field(..., min_length=1, max_length=32)
    test_date: date
    protocol: str = Field(..., min_length=2, max_length=128)
    reference_device: Optional[str] = None
    notes: Optional[str] = None


class FitnessTestRead(FitnessTestCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    athlete_id: str


class CompetitionResultCreate(BaseModel):
    event: str = Field(..., min_length=2, max_length=255)
    competition_date: date
    result_value: str = Field(..., min_length=1, max_length=128)
    level: Optional[str] = None
    conditions: Dict[str, Any] = Field(default_factory=dict)


class CompetitionResultRead(CompetitionResultCreate):
    model_config = ConfigDict(from_attributes=True)
    id: str
    athlete_id: str


class AthleteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    pseudonym_id: str
    display_name: str
    sport: str
    age_category: str
    training_age_years: Optional[float] = None
    baseline_cmj_cm: Optional[float] = None
    baseline_date: Optional[date] = None
    coach_id: str
    context_metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    fitness_tests: List[FitnessTestRead] = Field(default_factory=list)
    competitions: List[CompetitionResultRead] = Field(default_factory=list)
