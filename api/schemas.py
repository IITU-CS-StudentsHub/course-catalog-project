from datetime import datetime
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

from models import COURSE_ID_PATTERN
from security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH


def _normalize_email(value: str) -> str:
    """Syntax check only (no DNS); the special-use domain .test is allowed for check_all.py."""
    try:
        result = validate_email(value.strip(), check_deliverability=False, test_environment=True)
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid e-mail address: {exc}") from None
    return result.normalized.lower()


Email = Annotated[str, Field(max_length=254), AfterValidator(_normalize_email)]

Level = Literal["beginner", "intermediate", "advanced"]
SortOrder = Literal["popular", "title"]
TagSlug = Annotated[str, Field(max_length=40, pattern=COURSE_ID_PATTERN)]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
    )


class CamelInput(CamelModel):
    """Request bodies: unknown fields are an error (for example, `likes` on a course)."""

    model_config = ConfigDict(extra="forbid")


# --- courses -----------------------------------------------------------------


class CourseTagOut(CamelModel):
    slug: str
    name: str


class CourseOut(CamelModel):
    id: str
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str
    enrolled_count: int = 0
    lessons_count: int = 0
    duration_seconds: int = 0
    average_rating: float | None = None
    reviews_count: int = 0
    tags: list[CourseTagOut] = Field(default_factory=list)


class CourseLikeStatus(CamelModel):
    liked: bool


class CourseUpdate(CamelInput):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    credits: int = Field(gt=0, le=60)
    is_elective: bool = False
    level: Level

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Title must have 3 to 120 characters")
        return value


class CourseCreate(CourseUpdate):
    id: str = Field(min_length=1, max_length=64, pattern=COURSE_ID_PATTERN)


# --- lessons --------------------------------------------------------------------------


class LessonIn(CamelInput):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(ge=1, le=21600)
    position: int | None = Field(default=None, ge=1, le=10_000)
    is_preview: bool = False

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Title must have 3 to 120 characters")
        return value


class LessonUpdate(LessonIn):
    duration_seconds: int | None = Field(default=None, ge=1, le=21600)


class LessonPublic(CamelModel):
    """What guests and students see in a course's lesson list (Table 5.1)."""

    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool
    has_poster: bool


class LessonAdmin(LessonPublic):
    course_id: str
    description: str
    has_video: bool
    video_type: str | None
    video_size: int | None
    video_status: str


class LessonDetail(LessonPublic):
    course_id: str
    description: str
    has_video: bool
    video_type: str | None


class LessonProgressIn(CamelInput):
    completed: bool = Field(strict=True)


class CourseProgressOut(CamelModel):
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


class CourseStats(CamelModel):
    course_id: str
    enrolled: int


# --- students, enrollments ---------------------------------------------------


class StudentIn(CamelInput):
    name: str = Field(min_length=2, max_length=100)
    email: Email

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must have at least 2 characters")
        return value


class StudentOut(CamelModel):
    id: int
    name: str
    email: str


class EnrollmentIn(CamelInput):
    course_id: str = Field(min_length=1, max_length=64)
    # A student may omit it (their own profile is used); an admin must set it.
    student_id: int | None = Field(default=None, ge=1)


class EnrollmentOut(CamelModel):
    id: int
    course_id: str
    student_id: int
    enrolled_at: datetime


class EnrollmentDetail(EnrollmentOut):
    course_title: str
    student_name: str


# --- auth ----------------------------------------------------------------------


class RegisterIn(CamelInput):
    email: Email
    name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must have at least 2 characters")
        return value


class Token(BaseModel):
    """Field names are set by RFC 6749 (snake_case) — an exception to camelCase."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class SessionToken(Token):
    refresh_token: str
    refresh_expires_in: int


class UserOut(CamelModel):
    id: int
    email: str
    role: str
    student_id: int | None
    name: str | None = None


class HealthOut(BaseModel):
    status: str


class ProblemOut(BaseModel):
    """RFC 9457 Problem Details (documented error shape)."""

    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None


def errors(*codes: int) -> dict:
    """OpenAPI `responses` entries for the listed error codes (DOC-05)."""
    descriptions = {
        401: "Not signed in or the token is invalid",
        403: "Signed in, but the role or right is missing",
        404: "Not found (also for someone else's object)",
        409: "Conflict with existing data",
        413: "Payload too large",
        415: "Unsupported media type",
        416: "Range not satisfiable",
        422: "Validation failed",
        429: "Too many requests",
        502: "Bad response from the AI model",
        503: "Service unavailable",
    }
    return {
        code: {
            "model": ProblemOut,
            "description": descriptions[code],
            "content": {"application/problem+json": {}},
        }
        for code in codes
    }
