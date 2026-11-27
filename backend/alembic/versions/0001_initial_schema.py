"""Initial AthleteLens AI schema (12 entities from Section 13)."""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "athletes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("pseudonym_id", sa.String(64), unique=True, nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("sport", sa.String(128), nullable=False),
        sa.Column("age_category", sa.String(64), nullable=False),
        sa.Column("training_age_years", sa.Float(), nullable=True),
        sa.Column("baseline_cmj_cm", sa.Float(), nullable=True),
        sa.Column("baseline_date", sa.Date(), nullable=True),
        sa.Column("coach_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("context_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("athlete_id", sa.String(36), sa.ForeignKey("athletes.id"), nullable=False),
        sa.Column("coach_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("movement", sa.String(64), nullable=False, server_default="countermovement_jump"),
        sa.Column("protocol_version", sa.String(32), nullable=False, server_default="cmj_v0.1"),
        sa.Column("video_uri", sa.String(512), nullable=True),
        sa.Column("annotated_uri", sa.String(512), nullable=True),
        sa.Column("landmarks_uri", sa.String(512), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("quality_status", sa.String(32), nullable=True),
        sa.Column("quality_reasons", sa.JSON(), nullable=False),
        sa.Column("capture_metadata", sa.JSON(), nullable=False),
        sa.Column("session_log", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "fitness_tests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("athlete_id", sa.String(36), sa.ForeignKey("athletes.id"), nullable=False),
        sa.Column("test_type", sa.String(128), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("units", sa.String(32), nullable=False),
        sa.Column("test_date", sa.Date(), nullable=False),
        sa.Column("protocol", sa.String(128), nullable=False),
        sa.Column("reference_device", sa.String(128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_table(
        "competition_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("athlete_id", sa.String(36), sa.ForeignKey("athletes.id"), nullable=False),
        sa.Column("event", sa.String(255), nullable=False),
        sa.Column("competition_date", sa.Date(), nullable=False),
        sa.Column("result_value", sa.String(128), nullable=False),
        sa.Column("level", sa.String(64), nullable=True),
        sa.Column("conditions", sa.JSON(), nullable=False),
    )
    op.create_table(
        "metrics",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("metric_id", sa.String(64), nullable=False),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("units", sa.String(32), nullable=False),
        sa.Column("uncertainty", sa.Float(), nullable=True),
        sa.Column("quality_status", sa.String(32), nullable=False),
        sa.Column("algorithm_version", sa.String(64), nullable=False),
        sa.Column("evidence_frames", sa.JSON(), nullable=False),
    )
    op.create_table(
        "rubrics",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(255), nullable=False),
        sa.Column("population", sa.String(255), nullable=False),
        sa.Column("reviewer", sa.String(128), nullable=True),
    )
    op.create_table(
        "flags",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("metric_id", sa.String(64), nullable=False),
        sa.Column("rubric_id", sa.String(64), nullable=False),
        sa.Column("rubric_version", sa.String(32), nullable=False),
        sa.Column("result", sa.String(32), nullable=False),
        sa.Column("reason_codes", sa.JSON(), nullable=False),
        sa.Column("evidence_frames", sa.JSON(), nullable=False),
        sa.Column("coach_cue", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "coach_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("flag_id", sa.String(36), sa.ForeignKey("flags.id"), nullable=False),
        sa.Column("coach_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("sessions.id"), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(128), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "consent_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("subject_athlete_id", sa.String(36), sa.ForeignKey("athletes.id"), nullable=False),
        sa.Column("purpose", sa.String(64), nullable=False),
        sa.Column("scope", sa.String(255), nullable=False),
        sa.Column("guardian_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("actor_id", sa.String(36), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource", sa.String(128), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    for tbl in [
        "audit_events", "consent_records", "reports", "coach_actions", "flags",
        "rubrics", "metrics", "competition_results", "fitness_tests", "sessions",
        "athletes", "users",
    ]:
        op.drop_table(tbl)
