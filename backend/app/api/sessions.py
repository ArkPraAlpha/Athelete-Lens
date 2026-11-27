"""Sessions router: upload, status, SSE stream, annotated video, grounded report, and PDF summary."""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import AsyncGenerator, List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import assert_athlete_access, assert_session_access, get_current_user, record_audit, require_coach_or_admin
from app.core.config import settings
from app.core.storage import get_storage
from app.db.models import Athlete, Flag, Report, SessionRecord, User
from app.db.session import SessionLocal, get_db
from app.schemas.reporting import GroundedReportResponse, ReportRequest
from app.schemas.session import SessionRead
from app.services.analytics import check_protocol_comparability
from app.services.ingestion import process_session_sync
from app.services.pdf_summary import render_session_summary_pdf
from app.services.reporting import generate_grounded_report

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _to_session_read(rec: SessionRecord) -> SessionRead:
    return SessionRead(
        id=rec.id,
        athlete_id=rec.athlete_id,
        coach_id=rec.coach_id,
        recorded_at=rec.recorded_at,
        movement=rec.movement,
        protocol_version=rec.protocol_version,
        status=rec.status,
        quality_status=rec.quality_status,
        quality_reasons=list(rec.quality_reasons or []),
        capture_metadata=dict(rec.capture_metadata or {}),
        session_log=dict(rec.session_log or {}),
        annotated_available=bool(rec.annotated_uri),
        metrics=list(rec.metrics),
        flags=list(rec.flags),
    )


@router.get("", response_model=List[SessionRead])
def list_sessions(
    athlete_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SessionRead]:
    stmt = select(SessionRecord).options(
        selectinload(SessionRecord.metrics),
        selectinload(SessionRecord.flags).selectinload(Flag.actions),
    )
    if athlete_id:
        stmt = stmt.where(SessionRecord.athlete_id == athlete_id)
    if current_user.role == "coach":
        stmt = stmt.where(SessionRecord.coach_id == current_user.id)
    elif current_user.role == "athlete":
        ath_ids = [a.id for a in db.scalars(select(Athlete).where(Athlete.user_id == current_user.id)).all()]
        stmt = stmt.where(SessionRecord.athlete_id.in_(ath_ids or ["__none__"]))
    rows = list(db.scalars(stmt.order_by(SessionRecord.recorded_at.desc())).all())
    return [_to_session_read(r) for r in rows]


@router.post("", response_model=SessionRead, status_code=status.HTTP_202_ACCEPTED)
async def upload_session(
    background_tasks: BackgroundTasks,
    athlete_id: str = Form(...),
    protocol_version: str = Form(default="cmj_v0.1"),
    camera_view: str = Form(default="side_90deg"),
    camera_angle_deviation_deg: float = Form(default=0.0),
    surface: str = Form(default="indoor_track"),
    device: str = Form(default="tripod_rear_camera"),
    trials_completed: int = Form(default=3),
    rest_interval_sec: int = Form(default=45),
    skeleton_only: bool = Form(default=False),
    video: UploadFile = File(...),
    current_user: User = Depends(require_coach_or_admin),
    db: Session = Depends(get_db),
) -> SessionRead:
    athlete = db.get(Athlete, athlete_id)
    if not athlete:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    assert_athlete_access(current_user, athlete)

    raw_bytes = await video.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded video file is empty.")

    session_id = str(uuid.uuid4())
    ext = (video.filename or "clip.mp4").rsplit(".", 1)[-1].lower()
    if ext not in {"mp4", "mov", "avi", "mkv"}:
        ext = "mp4"

    storage = get_storage()
    video_uri = storage.save_bytes(f"sessions/{session_id}/original.{ext}", raw_bytes)

    record = SessionRecord(
        id=session_id,
        athlete_id=athlete.id,
        coach_id=current_user.id,
        movement="countermovement_jump",
        protocol_version=protocol_version,
        video_uri=video_uri,
        status="queued",
        capture_metadata={
            "camera_view": camera_view,
            "camera_angle_deviation_deg": camera_angle_deviation_deg,
            "surface": surface,
            "device": device,
            "skeleton_only": skeleton_only,
            "original_filename": video.filename,
        },
        session_log={
            "surface": surface,
            "camera_view": camera_view,
            "trials_completed": trials_completed,
            "rest_interval_sec": rest_interval_sec,
        },
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    record_audit(db, current_user.id, "session.upload", f"session:{record.id}")

    # Dispatch to ARQ Redis queue if enabled, otherwise FastAPI BackgroundTasks
    enqueued = False
    if settings.use_arq_queue:
        try:
            from arq import create_pool
            from arq.connections import RedisSettings

            pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
            await pool.enqueue_job("process_session_job", record.id)
            await pool.close()
            enqueued = True
        except Exception:
            enqueued = False

    if not enqueued:
        background_tasks.add_task(process_session_sync, record.id)

    return _to_session_read(record)


@router.get("/{session_id}", response_model=SessionRead)
def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SessionRead:
    stmt = (
        select(SessionRecord)
        .where(SessionRecord.id == session_id)
        .options(
            selectinload(SessionRecord.metrics),
            selectinload(SessionRecord.flags).selectinload(Flag.actions),
        )
    )
    record = db.scalar(stmt)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")
    athlete = db.get(Athlete, record.athlete_id)
    assert athlete is not None
    assert_session_access(current_user, record, athlete)
    return _to_session_read(record)


@router.get("/{session_id}/stream")
async def stream_session_progress(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    record = db.get(SessionRecord, session_id)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")
    athlete = db.get(Athlete, record.athlete_id)
    assert athlete is not None
    assert_session_access(current_user, record, athlete)

    async def event_generator() -> AsyncGenerator[str, None]:
        for _ in range(30):
            with SessionLocal() as poll_db:
                rec = poll_db.get(SessionRecord, session_id)
                if not rec:
                    break
                payload = {
                    "session_id": rec.id,
                    "status": rec.status,
                    "quality_status": rec.quality_status,
                }
                yield f"data: {json.dumps(payload)}\n\n"
                if rec.status in {"completed", "failed"}:
                    break
            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/{session_id}/annotated")
def get_annotated_video(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    record = db.get(SessionRecord, session_id)
    if not record or not record.annotated_uri:
        raise HTTPException(status_code=404, detail="Annotated video not available for this session.")
    athlete = db.get(Athlete, record.athlete_id)
    assert athlete is not None
    assert_session_access(current_user, record, athlete)

    path = get_storage().resolve_local_path(record.annotated_uri)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Annotated media file missing on storage.")
    record_audit(db, current_user.id, "session.annotated.view", f"session:{record.id}")
    return FileResponse(path, media_type="video/mp4", filename=f"{record.id}_annotated.mp4")


@router.post("/{session_id}/report", response_model=GroundedReportResponse)
def create_session_report(
    session_id: str,
    req: ReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GroundedReportResponse:
    stmt = (
        select(SessionRecord)
        .where(SessionRecord.id == session_id)
        .options(selectinload(SessionRecord.metrics), selectinload(SessionRecord.flags))
    )
    record = db.scalar(stmt)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")
    athlete = db.get(Athlete, record.athlete_id)
    assert athlete is not None
    assert_session_access(current_user, record, athlete)

    # Locate previous comparable session of the SAME athlete for deterministic direction
    prior_sessions = list(
        db.scalars(
            select(SessionRecord)
            .where(SessionRecord.athlete_id == athlete.id, SessionRecord.recorded_at < record.recorded_at)
            .options(selectinload(SessionRecord.metrics))
            .order_by(SessionRecord.recorded_at.desc())
        ).all()
    )

    prev_comparable = None
    comparable = record.quality_status != "not_comparable"
    for ps in prior_sessions:
        ok, _ = check_protocol_comparability(
            ps.protocol_version, ps.capture_metadata or {},
            record.protocol_version, record.capture_metadata or {},
            record.quality_status,
        )
        if ok:
            prev_comparable = ps
            break

    metrics_data = []
    for m in record.metrics:
        ref_val = None
        if prev_comparable:
            pm = next((x for x in prev_comparable.metrics if x.metric_id == m.metric_id), None)
            ref_val = pm.value if pm else None
        elif m.metric_id == "cmj.height.v1":
            ref_val = athlete.baseline_cmj_cm
        metrics_data.append(
            {
                "metric_id": m.metric_id,
                "value": m.value,
                "units": m.units,
                "uncertainty": m.uncertainty,
                "quality_status": m.quality_status,
                "reference_value": ref_val,
                "comparable": comparable,
            }
        )

    report_id = str(uuid.uuid4())
    grounded = generate_grounded_report(
        report_id=report_id,
        session_id=record.id,
        pseudonym_id=athlete.pseudonym_id,
        protocol_version=record.protocol_version,
        quality_status=record.quality_status or "insufficient_evidence",
        quality_reasons=list(record.quality_reasons or []),
        metrics_data=metrics_data,
        coach_cues=[f.coach_cue for f in record.flags],
        language=req.language,
        provider_override=req.provider_override,
    )

    db.add(
        Report(
            id=report_id,
            session_id=record.id,
            content=grounded.model_dump(mode="json"),
            provider=grounded.provider,
            model_version=grounded.model_version,
            verification_status=grounded.verification_status,
        )
    )
    db.commit()
    record_audit(db, current_user.id, "session.report.generate", f"session:{record.id}")
    return grounded


@router.get("/{session_id}/summary.pdf")
def download_session_summary_pdf(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    stmt = (
        select(SessionRecord)
        .where(SessionRecord.id == session_id)
        .options(selectinload(SessionRecord.metrics), selectinload(SessionRecord.flags))
    )
    record = db.scalar(stmt)
    if not record:
        raise HTTPException(status_code=404, detail="Session not found.")
    athlete = db.get(Athlete, record.athlete_id)
    assert athlete is not None
    assert_session_access(current_user, record, athlete)

    pdf_bytes = render_session_summary_pdf(record, athlete)
    record_audit(db, current_user.id, "session.summary_pdf.download", f"session:{record.id}")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="athletelens_{record.id[:8]}.pdf"'},
    )
