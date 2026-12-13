"""Sign-in, registration and permission dependencies (FR-03, SEC-01..03)."""

from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

import services
from db import get_db
from logs import audit
from models import User
from problem import ApiError
from rate_limit import login_failures
from schemas import RegisterIn, Token, errors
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


def unauthorized(detail: str) -> ApiError:
    return ApiError(401, "unauthorized", detail, headers={"WWW-Authenticate": "Bearer"})


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email))
    hashed = user.password_hash if user is not None else DUMMY_HASH
    valid = password_hash.verify(password, hashed)
    return user if user is not None and valid else None


def issue_token(user: User) -> Token:
    return Token(access_token=create_access_token(user.id), expires_in=token_lifetime_seconds())


@router.post(
    "/login",
    response_model=Token,
    summary="Sign in with e-mail and password (OAuth2 password form)",
    responses=errors(401, 422, 429),
)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep, request: Request):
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
    return issue_token(user)


@router.post(
    "/register",
    response_model=Token,
    status_code=201,
    summary="Create a student account and sign in",
    responses=errors(409, 422),
)
def register(data: RegisterIn, db: SessionDep):
    user = services.register_student(
        db, str(data.email), data.name, password_hash.hash(data.password)
    )
    audit("register", user_id=user.id)
    return issue_token(user)


# --- dependencies -------------------------------------------------------------------


def get_optional_user(
    token: Annotated[str | None, Depends(oauth2_scheme)], db: SessionDep, request: Request
) -> User | None:
    if token is None:
        return None
    try:
        user_id = read_access_token(token)
    except jwt.InvalidTokenError:
        raise unauthorized("Invalid or expired token") from None
    user = db.get(User, user_id)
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
