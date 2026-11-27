"""Session ingestion and background CV + rubric execution service."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from assessment.engine import RubricEngine
from app.core.config import settings
from app.core.logging import get_logger
from app.core.storage import get_storage
from app.db.models import Flag, Metric, SessionRecord
from app.db.session import SessionLocal
from cv.pipeline import run_cmj_pipeline

logger = get_logger("athletelens.ingestion")


def process_session_sync(session_id: str, db: Optional[Session] = None) -> None:
    """
    Execute the Measure -> Assess pipeline for a queued SessionRecord and persist
    metrics, quality status, flags, annotated video URI, and landmarks URI.
    """
    owns_db = db is None
    session_db = db or SessionLocal()
    try:
        record = session_db.get(SessionRecord, session_id)
        if record is None:
            logger.warning("session_not_found", session_id=session_id)
            return

        record.status = "processing"
        session_db.commit()

        storage = get_storage()
        if not record.video_uri:
            record.status = "failed"
            record.quality_status = "insufficient_evidence"
            record.quality_reasons = ["missing_video_uri"]
            session_db.commit()
            return

        video_path = storage.resolve_local_path(record.video_uri)
        out_dir = storage.root / "sessions" / record.id / "derived"

        cv_result = run_cmj_pipeline(
            video_path=video_path,
            output_dir=out_dir,
            protocol_metadata=record.capture_metadata or {},
            pose_model_path=settings.pose_model_path,
            skeleton_only=bool((record.capture_metadata or {}).get("skeleton_only", False)),
            allow_pose_fallback=True,
        )

        # Clear any prior derived metrics/flags if reprocessing
        session_db.query(Metric).filter(Metric.session_id == record.id).delete()
        session_db.query(Flag).filter(Flag.session_id == record.id).delete()

        # Persist metrics
        for metric_id, mdata in cv_result.metrics.items():
            session_db.add(
                Metric(
                    session_id=record.id,
                    metric_id=metric_id,
                    value=mdata.get("value"),
                    units=str(mdata.get("units", "")),
                    uncertainty=mdata.get("uncertainty"),
                    quality_status=str(mdata.get("quality_status", cv_result.quality.status)),
                    algorithm_version=cv_result.model_version,
                    evidence_frames=list(mdata.get("evidence_frames", [])),
                )
            )

        # Evaluate versioned rubrics (Assess layer)
        engine = RubricEngine()
        for rubric in engine.list_rubrics():
            if rubric.movement != record.movement:
                continue
            m_payload = cv_result.metrics.get(rubric.rule_id)
            ev = engine.evaluate_metric(
                rule_id=rubric.rule_id,
                metric_payload=m_payload,
                quality_diagnostics=cv_result.quality.diagnostics,
                session_quality_status=cv_result.quality.status,
                session_reason_codes=cv_result.quality.reason_codes,
            )
            if ev.requires_flag:
                session_db.add(
                    Flag(
                        session_id=record.id,
                        metric_id=rubric.rule_id,
                        rubric_id=rubric.rule_id,
                        rubric_version=rubric.version,
                        result=ev.result,
                        reason_codes=ev.reason_codes,
                        evidence_frames=ev.evidence_frames,
                        coach_cue=ev.coach_cue,
                        status="pending",
                    )
                )

        if cv_result.annotated_video_path:
            rel_ann = Path(cv_result.annotated_video_path).resolve().relative_to(storage.root)
            record.annotated_uri = f"local://{rel_ann.as_posix()}"
        if cv_result.landmarks_parquet_path:
            rel_lm = Path(cv_result.landmarks_parquet_path).resolve().relative_to(storage.root)
            record.landmarks_uri = f"local://{rel_lm.as_posix()}"

        record.quality_status = cv_result.quality.status
        record.quality_reasons = cv_result.quality.reason_codes
        record.capture_metadata = {
            **(record.capture_metadata or {}),
            "probed_fps": cv_result.probe.effective_fps,
            "probed_resolution": f"{cv_result.probe.width}x{cv_result.probe.height}",
            "probed_rotation_deg": cv_result.probe.rotation_deg,
            "is_vfr": cv_result.probe.is_vfr,
            "pose_model_version": cv_result.model_version,
            "used_pose_fallback": cv_result.used_pose_fallback,
        }
        record.status = "completed"
        session_db.commit()
    except Exception as exc:
        logger.error("session_processing_failed", session_id=session_id, error=str(exc))
        record = session_db.get(SessionRecord, session_id)
        if record:
            record.status = "failed"
            record.quality_status = "insufficient_evidence"
            record.quality_reasons = [f"pipeline_error:{type(exc).__name__}"]
            session_db.commit()
    finally:
        if owns_db:
            session_db.close()
