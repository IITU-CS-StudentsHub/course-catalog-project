"""Authenticated course recommendations (AI-01–04)."""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from advisor import Candidate, Interests, Recommendations, advise
from ai_provider import AIUnavailable, InvalidAIResponse, structured
from auth import CurrentUser
from config import settings
from course_index import search_catalog
from db import get_db
from embeddings import embed
from models import Course, Enrollment
from problem import ApiError
from rate_limit import ai_requests
from schemas import CamelInput, CamelModel, errors

router = APIRouter(tags=["AI"])
SessionDep = Annotated[Session, Depends(get_db)]
CATALOG_PROMPT = Path(__file__).parents[1].joinpath("prompts", "catalog.md").read_text(encoding="utf-8")
NO_COURSES = "There are no suitable courses in the catalog"


def limit_ai(user: CurrentUser) -> None:
    retry_after = ai_requests.check_and_hit(str(user.id))
    if retry_after:
        raise ApiError(429, "rate-limited", "Try again in a minute", headers={"Retry-After": str(retry_after)})


def load_candidates(db: Session, student_id: int | None, course_ids: set[str] | None = None) -> list[Candidate]:
    stmt = select(Course.id, Course.title, Course.description, Course.credits, Course.level)
    if course_ids is not None:
        stmt = stmt.where(Course.id.in_(course_ids))
    if student_id is not None:
        enrolled = select(Enrollment.id).where(
            Enrollment.student_id == student_id, Enrollment.course_id == Course.id,
        )
        stmt = stmt.where(~enrolled.exists())
    try:
        return [Candidate(**row._mapping) for row in db.execute(stmt)]
    finally:
        db.close()


@router.post(
    "/ai/recommend", response_model=Recommendations,
    summary="Recommend catalog courses for the signed-in user's interests",
    responses=errors(401, 422, 429, 502, 503),
)
async def recommendations(data: Interests, db: SessionDep, user: CurrentUser):
    limit_ai(user)
    student_id = user.student_id if user.role == "student" else None
    candidates = await run_in_threadpool(load_candidates, db, student_id)
    try:
        result = await advise(data.interests, candidates)
    except AIUnavailable:
        raise ApiError(503, "ai-unavailable", "Recommendations are temporarily unavailable") from None
    except InvalidAIResponse:
        raise ApiError(502, "ai-bad-response", "The assistant could not produce valid course recommendations") from None
    if result.recommendations:
        course_ids = {item.course_id for item in result.recommendations}
        # The catalog or enrollments can change while the provider generates a response.
        still_eligible = await run_in_threadpool(load_candidates, db, student_id, course_ids)
        eligible_ids = {course["id"] for course in still_eligible}
        result.recommendations = [item for item in result.recommendations if item.course_id in eligible_ids]
    return result


class CourseMatch(CamelModel):
    course_id: str
    title: str
    score: float


class Question(CamelInput):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class CatalogAnswerDraft(CamelInput):
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1800)]
    course_ids: list[str]


class CatalogAnswer(CamelModel):
    answer: str
    sources: list[CourseMatch]
    mode: Literal["mock", "live"]


async def find_courses(text: str, limit: int, db: Session) -> list[dict]:
    await run_in_threadpool(db.close)
    try:
        vector, = await embed([text])
    except AIUnavailable:
        raise ApiError(503, "ai-unavailable", "Course search is temporarily unavailable") from None
    return await run_in_threadpool(search_catalog, db, vector, limit)


@router.get(
    "/search", response_model=list[CourseMatch], summary="Search the catalog by cosine similarity",
    responses=errors(401, 422, 429, 503),
)
async def search(db: SessionDep, user: CurrentUser,
                 q: Annotated[str, Query(min_length=2, max_length=200)],
                 limit: Annotated[int, Query(ge=1, le=10)] = 5):
    limit_ai(user)
    return await find_courses(q, limit, db)


@router.post(
    "/ai/ask", response_model=CatalogAnswer, summary="Answer a question using retrieved catalog courses",
    responses=errors(401, 422, 429, 502, 503),
)
async def ask(data: Question, db: SessionDep, user: CurrentUser):
    limit_ai(user)
    matches = await find_courses(data.question, 4, db)
    if not matches:
        return CatalogAnswer(answer=NO_COURSES, sources=[], mode=settings.ai_mode)
    sources = [CourseMatch.model_validate(row) for row in matches]
    if settings.ai_mode == "mock":
        answer = "\n\n".join(
            f"{row['title']}. {row['description'][:400] or 'See the course page for details.'}" for row in matches
        )
        return CatalogAnswer(answer=answer, sources=sources, mode="mock")

    public = [{key: row[key] for key in ("course_id", "title", "description", "credits", "level")} for row in matches]
    try:
        result = await structured("ask", CatalogAnswerDraft, CATALOG_PROMPT, {"courses": public},
                                  {"question": data.question})
    except AIUnavailable:
        raise ApiError(503, "ai-unavailable", "Catalog answers are temporarily unavailable") from None
    except InvalidAIResponse:
        raise ApiError(502, "ai-bad-response", "The assistant could not produce a valid catalog answer") from None
    selected = set(result.course_ids)
    sources = [source for source in sources if source.course_id in selected]
    return CatalogAnswer(answer=result.answer if sources else NO_COURSES, sources=sources, mode="live")
