"""REST errors in the Problem Details format (RFC 9457) — API-01, SEC-12."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from logs import audit
from services import ServiceError

BASE = "https://example.com/problems/"
logger = logging.getLogger("api.errors")

# Business-rule codes (shared with GraphQL userErrors) -> (HTTP status, title).
PROBLEMS: dict[str, tuple[int, str]] = {
    "email-taken": (409, "Email already in use"),
    "already-enrolled": (409, "Already enrolled"),
    "course-id-taken": (409, "Course id already exists"),
    "course-has-enrollments": (409, "Course has enrollments"),
    "enrollment-has-certificate": (409, "Enrollment has an active certificate"),
    "course-not-found": (404, "Course not found"),
    "student-not-found": (404, "Student not found"),
    "enrollment-not-found": (404, "Enrollment not found"),
    "lesson-not-found": (404, "Lesson not found"),
    "video-not-found": (404, "Video not found"),
    "not-enrolled": (403, "Enrollment required"),
    "student-profile-required": (403, "Student profile required"),
    "already-favorited": (409, "Course is already a favorite"),
    "favorite-not-found": (404, "Favorite not found"),
    "tag-exists": (409, "Tag already exists"),
    "tag-not-found": (404, "Tag not found"),
    "already-reviewed": (409, "Course is already reviewed"),
    "review-not-found": (404, "Review not found"),
}

# Default problem type for a bare HTTP status.
DEFAULT_TYPES: dict[int, str] = {
    400: "bad-request",
    401: "unauthorized",
    403: "forbidden",
    404: "not-found",
    405: "method-not-allowed",
    409: "conflict",
    413: "payload-too-large",
    415: "unsupported-media-type",
    416: "range-not-satisfiable",
    422: "validation-error",
    429: "rate-limited",
    500: "internal-error",
    502: "bad-gateway",
    503: "service-unavailable",
}


class ApiError(StarletteHTTPException):
    """An HTTP error with an explicit problem type (the end of the `type` URL)."""

    def __init__(
        self,
        status_code: int,
        slug: str | None = None,
        detail: str | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.slug = slug or DEFAULT_TYPES.get(status_code, "about-blank")


def problem(
    request: Request,
    status: int,
    slug: str,
    title: str | None = None,
    detail: str | None = None,
    headers: dict | None = None,
    **extra,
) -> JSONResponse:
    body: dict = {
        "type": BASE + slug,
        "title": title or HTTPStatus(status).phrase,
        "status": status,
    }
    if detail:
        body["detail"] = detail
    body["instance"] = request.url.path
    body.update(extra)
    return JSONResponse(
        content=body, status_code=status, headers=headers, media_type="application/problem+json"
    )


def _audit_refusal(request: Request, status: int, slug: str) -> None:
    if status in (401, 403, 429):
        audit(
            "refused",
            status=status,
            type=slug,
            method=request.method,
            path=request.url.path,
            user_id=getattr(request.state, "user_id", None),
        )


def _field_name(loc: tuple) -> str:
    parts = [str(p) for p in loc]
    if parts and parts[0] in ("body", "query", "path", "header", "cookie"):
        parts = parts[1:]
    return ".".join(parts) or "body"


def install(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def on_service_error(request: Request, exc: ServiceError):
        status, title = PROBLEMS[exc.code]
        _audit_refusal(request, status, exc.code)
        return problem(request, status, exc.code, title, exc.message)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        errors = []
        for err in exc.errors():
            message = str(err.get("msg", "Invalid value"))
            if err.get("type") == "extra_forbidden":
                message = "This field is not allowed"
            errors.append({"field": _field_name(tuple(err.get("loc", ()))), "message": message})
        return problem(
            request,
            422,
            "validation-error",
            "Validation failed",
            f"{len(errors)} invalid value(s) in the request",
            errors=errors,
        )

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        slug = getattr(exc, "slug", None) or DEFAULT_TYPES.get(exc.status_code, "about-blank")
        phrase = HTTPStatus(exc.status_code).phrase
        detail = exc.detail if isinstance(exc.detail, str) and exc.detail != phrase else None
        _audit_refusal(request, exc.status_code, slug)
        return problem(request, exc.status_code, slug, phrase, detail, headers=exc.headers)

    @app.exception_handler(OperationalError)
    async def on_db_unavailable(request: Request, exc: OperationalError):
        # SEC-12: no SQL text, host names or passwords in the response.
        logger.error("database unavailable: %s", type(exc.orig).__name__ if exc.orig else "error")
        return problem(request, 503, "service-unavailable", detail="The service is temporarily unavailable")

    @app.exception_handler(DBAPIError)
    async def on_db_error(request: Request, exc: DBAPIError):
        if exc.connection_invalidated:
            logger.error("database connection lost")
            return problem(request, 503, "service-unavailable", detail="The service is temporarily unavailable")
        logger.error("database error: %s", type(exc.orig).__name__ if exc.orig else "error")
        return problem(request, 500, "internal-error", detail="Unexpected error")

    @app.exception_handler(Exception)
    async def on_unexpected(request: Request, exc: Exception):
        logger.error("unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path)
        return problem(request, 500, "internal-error", detail="Unexpected error")
