"""Passwords and tokens: no HTTP, only cryptography (SEC-02)."""

from datetime import UTC, datetime

import jwt
from pwdlib import PasswordHash

from config import settings

ALGORITHM = "HS256"
ISSUER = "course-catalog-api"
MIN_PASSWORD_LENGTH = 15
MAX_PASSWORD_LENGTH = 128

password_hash = PasswordHash.recommended()  # Argon2id
# Verified when no user has this e-mail, so both refusals take the same time (SEC-03).
DUMMY_HASH = password_hash.hash("not-a-real-password-just-for-timing")


def token_lifetime_seconds() -> int:
    return settings.access_token_minutes * 60


def create_access_token(user_id: int, session_id: int, expires_at: datetime) -> str:
    claims = {
        "sub": str(user_id),
        "sid": session_id,
        "iss": ISSUER,
        "iat": datetime.now(UTC),
        "exp": expires_at,
    }
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)


def read_access_token(token: str) -> tuple[int, int | None]:
    """Read the user and session IDs. Existing tokens have no session ID."""
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        options={"require": ["exp", "sub", "iss"]},
    )
    try:
        return int(claims["sub"]), int(claims["sid"]) if "sid" in claims else None
    except (TypeError, ValueError):
        raise jwt.InvalidTokenError("Invalid user or session id") from None
