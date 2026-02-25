"""JWT utilities and password hashing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Key material ─────────────────────────────────────────────────────────────

_private_key: str | None = None
_public_key: str | None = None


def _load_keys() -> tuple[str, str]:
    """Load RSA keys for RS256 from file paths, or fall-back to shared secret."""
    global _private_key, _public_key  # noqa: PLW0603
    if _private_key and _public_key:
        return _private_key, _public_key

    if settings.jwt_algorithm.startswith("RS"):
        priv_path = settings.jwt_private_key_path
        pub_path = settings.jwt_public_key_path
        if not priv_path or not pub_path:
            raise RuntimeError("RS256 requires JWT_PRIVATE_KEY_PATH and JWT_PUBLIC_KEY_PATH")
        _private_key = Path(priv_path).read_text()
        _public_key = Path(pub_path).read_text()
    else:
        _private_key = settings.jwt_secret_key
        _public_key = settings.jwt_secret_key

    return _private_key, _public_key


# ── Password hashing ────────────────────────────────────────────────────────


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


# ── JWT tokens ───────────────────────────────────────────────────────────────


def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    priv, _ = _load_keys()
    payload = data.copy()
    expire = datetime.now(UTC) + (
        expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )
    payload.update({"exp": expire, "iat": datetime.now(UTC), "type": "access"})
    return jwt.encode(payload, priv, algorithm=settings.jwt_algorithm)


def create_refresh_token(data: dict[str, Any]) -> str:
    priv, _ = _load_keys()
    payload = data.copy()
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_refresh_token_expire_minutes)
    payload.update({"exp": expire, "iat": datetime.now(UTC), "type": "refresh"})
    return jwt.encode(payload, priv, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token. Raises JWTError on failure."""
    _, pub = _load_keys()
    try:
        return jwt.decode(token, pub, algorithms=[settings.jwt_algorithm])
    except JWTError:
        raise
