"""Pytest fixtures for isolated SQLite test DB, synthetic CMJ clip, and FastAPI TestClient."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.auth import hash_password
from app.db.models import Base, User
from app.db.session import get_db
from app.main import app


def create_synthetic_mp4(path: Path, fps: float = 60.0, num_frames: int = 120) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (640, 480))
    for i in range(num_frames):
        frame = np.full((480, 640, 3), 24, dtype=np.uint8)
        cv2.putText(frame, f"CMJ {i}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (220, 220, 220), 2)
        writer.write(frame)
    writer.release()
    return path


@pytest.fixture()
def synthetic_video(tmp_path: Path) -> Path:
    return create_synthetic_mp4(tmp_path / "cmj_60fps.mp4", fps=60.0, num_frames=120)


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.core.config.settings.media_dir", str(tmp_path / "media"))
    monkeypatch.setattr("app.services.ingestion.SessionLocal", TestingSession)

    db = TestingSession()
    coach = User(
        email="coach@test.local",
        full_name="Test Coach",
        role="coach",
        hashed_password=hash_password("secret123"),
    )
    other_coach = User(
        email="other@test.local",
        full_name="Other Coach",
        role="coach",
        hashed_password=hash_password("secret123"),
    )
    db.add_all([coach, other_coach])
    db.commit()
    db.close()

    with TestClient(app) as tc:
        yield tc

    app.dependency_overrides.clear()
