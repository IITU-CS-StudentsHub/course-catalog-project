"""Passwords and tokens: no HTTP, only cryptography (SEC-02)."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from config import settings

ALGORITHM = "HS256"
ISSUER = "course-catalog-api"

password_hash = PasswordHash.recommended()  # Argon2id
# Verified when no user has this e-mail, so both refusals take the same time (SEC-03).
DUMMY_HASH = password_hash.hash("not-a-real-password-just-for-timing")


def token_lifetime_seconds() -> int:
    return settings.access_token_minutes * 60


def create_access_token(user_id: int) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(seconds=token_lifetime_seconds()),
    }
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)


def read_access_token(token: str) -> int:
    """Returns the user id or raises jwt.InvalidTokenError."""
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        options={"require": ["exp", "sub", "iss"]},
    )
    try:
        return int(claims["sub"])
    except (TypeError, ValueError):
        raise jwt.InvalidTokenError("sub is not a user id") from None
