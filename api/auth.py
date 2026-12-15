"""Sign-in, session refresh, registration and permission dependencies."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

import services
from db import get_db
from logs import audit
from models import RefreshSession, User
from problem import ApiError
from rate_limit import login_failures
from schemas import RegisterIn, SessionToken, Token, errors
from security import (
    DUMMY_HASH,
    create_access_token,
    password_hash,
    read_access_token,
    token_lifetime_seconds,
)

SessionDep = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
router = APIRouter(prefix="/auth", tags=["auth"])

INVALID_CREDENTIALS = "Incorrect e-mail or password"
SESSION_LIFETIME_SECONDS = 12 * 60 * 60
BearerToken = Annotated[str | None, Depends(oauth2_scheme)]


def unauthorized(detail: str) -> ApiError:
    return ApiError(401, "unauthorized", detail, headers={"WWW-Authenticate": "Bearer"})


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email))
    hashed = user.password_hash if user is not None else DUMMY_HASH
    valid = password_hash.verify(password, hashed)
    return user if user is not None and valid else None


def access_token_for(session: RefreshSession) -> Token:
    now = datetime.now(UTC)
    expires_at = min(session.expires_at, now + timedelta(seconds=token_lifetime_seconds()))
    return Token(
        access_token=create_access_token(session.user_id, session.id, expires_at),
        expires_in=max(1, int((expires_at - now).total_seconds())),
    )


def start_session(db: Session, user: User, response: Response) -> SessionToken:
    refresh_token = token_urlsafe(32)
    now = datetime.now(UTC)
    db.execute(delete(RefreshSession).where(RefreshSession.expires_at <= now))
    session = RefreshSession(
        user_id=user.id,
        token_hash=sha256(refresh_token.encode()).hexdigest(),
        expires_at=now + timedelta(seconds=SESSION_LIFETIME_SECONDS),
    )
    db.add(session)
    db.flush()
    access = access_token_for(session)
    services.commit(db)
    response.headers["Cache-Control"] = "no-store"
    return SessionToken(
        **access.model_dump(), refresh_token=refresh_token, refresh_expires_in=SESSION_LIFETIME_SECONDS,
    )


def refresh_token_hash(token: BearerToken) -> str:
    if token is None or len(token) != 43:
        raise unauthorized("Invalid or expired refresh token")
    return sha256(token.encode()).hexdigest()


RefreshTokenHash = Annotated[str, Depends(refresh_token_hash)]


@router.post(
    "/login",
    response_model=SessionToken,
    summary="Sign in with e-mail and password (OAuth2 password form)",
    responses=errors(401, 422, 429),
)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep, request: Request, response: Response):
    email = services.normalize_email(form.username)
    retry_after = login_failures.retry_after(email)
    if retry_after:
        audit("login.rate_limited", email=email)
        raise ApiError(
            429, "rate-limited", "Too many failed sign-in attempts, try again later",
            headers={"Retry-After": str(retry_after)},
        )
    user = authenticate(db, email, form.password)
    if user is None:
        login_failures.hit(email)
        audit("login.failed", email=email)
        raise unauthorized(INVALID_CREDENTIALS)
    login_failures.reset(email)
    request.state.user_id = user.id
    return start_session(db, user, response)


@router.post(
    "/register",
    response_model=SessionToken,
    status_code=201,
    summary="Create a student account and sign in",
    responses=errors(409, 422),
)
def register(data: RegisterIn, db: SessionDep, response: Response):
    user = services.register_student(
        db, str(data.email), data.name, password_hash.hash(data.password)
    )
    audit("register", user_id=user.id)
    return start_session(db, user, response)


@router.post(
    "/refresh", response_model=Token, summary="Renew access using the refresh token as a bearer credential",
    responses=errors(401),
)
def refresh(db: SessionDep, token_hash: RefreshTokenHash, response: Response):
    session = db.scalar(select(RefreshSession).where(
        RefreshSession.token_hash == token_hash,
        RefreshSession.expires_at > func.now(),
    ))
    if session is None:
        raise unauthorized("Invalid or expired refresh token")
    response.headers["Cache-Control"] = "no-store"
    return access_token_for(session)


@router.post(
    "/logout", status_code=204, summary="End the session identified by the refresh bearer credential",
    responses=errors(401),
)
def logout(db: SessionDep, token_hash: RefreshTokenHash):
    db.execute(delete(RefreshSession).where(RefreshSession.token_hash == token_hash))
    services.commit(db)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


# --- dependencies -------------------------------------------------------------------


def get_optional_user(token: BearerToken, db: SessionDep, request: Request) -> User | None:
    if token is None:
        return None
    try:
        user_id, session_id = read_access_token(token)
    except jwt.InvalidTokenError:
        raise unauthorized("Invalid or expired token") from None
    if session_id is None:
        user = db.get(User, user_id)
    else:
        user = db.scalar(select(User).join(RefreshSession, RefreshSession.user_id == User.id).where(
            User.id == user_id, RefreshSession.id == session_id, RefreshSession.expires_at > func.now(),
        ))
    if user is None:
        raise unauthorized("Invalid or expired token")
    request.state.user_id = user.id
    return user


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise unauthorized("Not authenticated")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise ApiError(403, "forbidden", "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
