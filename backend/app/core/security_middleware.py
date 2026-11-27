"""Production security headers middleware and startup secret validation."""

from __future__ import annotations

import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings


def validate_production_security() -> None:
    """Block startup in ENV=production if insecure default JWT_SECRET is still configured."""
    env = os.getenv("ENV", "development").lower()
    if env == "production":
        if len(settings.jwt_secret) < 32 or "change-me" in settings.jwt_secret or "dev-only" in settings.jwt_secret:
            raise RuntimeError(
                "Refusing to start in ENV=production with a weak or default JWT_SECRET. "
                "Generate a 32+ byte random secret."
            )


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.url.scheme == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response
