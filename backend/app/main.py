"""AthleteLens AI FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import athletes, auth, dashboards, flags, governance, sessions, tools
from app.core.config import settings
from app.core.security_middleware import SecurityHeadersMiddleware, validate_production_security
from app.db.models import Base
from app.db.session import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_production_security()
    if settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AthleteLens AI",
    version="0.3.0",
    description=(
        "Coach-reviewable movement assessment and longitudinal athlete monitoring API. "
        "Separates Measure (CV), Assess (versioned rubrics), Explain (grounded reports), and Present."
    ),
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(athletes.router)
app.include_router(sessions.router)
app.include_router(flags.router)
app.include_router(dashboards.router)
app.include_router(governance.router)
app.include_router(tools.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "llm_provider": settings.llm_provider, "storage": settings.storage_backend}
