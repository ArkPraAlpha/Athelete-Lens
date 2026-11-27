"""OAuth2 + JWT authentication and password hashing helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.core.config import settings


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 (works everywhere without C-ext issues)."""
    salt = hashlib.sha256(f"{settings.jwt_secret}:{password[:4]}".encode()).hexdigest()[:16]
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if hashed_password.startswith("pbkdf2_sha256$"):
        parts = hashed_password.split("$")
        if len(parts) != 3:
            return False
        _, salt, expected = parts
        dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), expected)
    return hmac.compare_digest(plain_password, hashed_password)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


def create_access_token(subject: str, role: str, expires_minutes: Optional[int] = None) -> str:
    """Create HS256 JWT (uses PyJWT if installed, otherwise standards-compliant stdlib HS256)."""
    exp = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes or settings.jwt_expire_minutes)
    payload: Dict[str, Any] = {"sub": subject, "role": role, "exp": int(exp.timestamp())}
    try:
        import jwt

        return str(jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm))
    except ImportError:
        header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        body = _b64url_encode(json.dumps(payload).encode())
        sig = hmac.new(settings.jwt_secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest()
        return f"{header}.{body}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        import jwt

        return dict(jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]))
    except ImportError:
        try:
            header_b64, body_b64, sig_b64 = token.split(".")
            expected_sig = hmac.new(
                settings.jwt_secret.encode(),
                f"{header_b64}.{body_b64}".encode(),
                hashlib.sha256,
            ).digest()
            if not hmac.compare_digest(_b64url_encode(expected_sig), sig_b64):
                return None
            payload = json.loads(_b64url_decode(body_b64).decode("utf-8"))
            if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
                return None
            return payload
        except Exception:
            return None
    except Exception:
        return None
