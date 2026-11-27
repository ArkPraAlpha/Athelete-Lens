"""ARQ Redis background worker for video processing jobs."""

from __future__ import annotations

from typing import Any, Dict

from arq.connections import RedisSettings

from app.core.config import settings
from app.services.ingestion import process_session_sync


async def process_session_job(ctx: Dict[str, Any], session_id: str) -> str:
    process_session_sync(session_id)
    return f"processed:{session_id}"


class WorkerSettings:
    functions = [process_session_job]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 4
    job_timeout = 300
