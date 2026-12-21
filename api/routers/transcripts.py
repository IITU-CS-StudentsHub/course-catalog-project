"""Transcript editing and grounded Q&A for authorised lesson viewers."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import StringConstraints
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

import services
import transcripts
from ai_provider import AIUnavailable, InvalidAIResponse, structured
from auth import AdminUser, CurrentUser
from config import settings
from db import get_db
from embeddings import embed
from problem import ApiError
from routers.ai import Question, limit_ai
from schemas import CamelInput, CamelModel, errors

router = APIRouter(tags=["lesson assistant"])
SessionDep = Annotated[Session, Depends(get_db)]
PROMPT = Path(__file__).parents[1].joinpath("prompts", "lesson.md").read_text(encoding="utf-8")
NO_ANSWER = "This lesson's transcript does not cover that question"


class TranscriptSaved(CamelModel):
    chunks: int


class Citation(CamelModel):
    start_seconds: int
    end_seconds: int


class LessonAnswer(CamelModel):
    answer: str
    citations: list[Citation]


class LessonDraft(CamelInput):
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1800)]
    chunk_indices: list[int]


@router.put(
    "/lessons/{lesson_id}/transcript", response_model=TranscriptSaved, summary="Index a timed lesson transcript (admin)",
    responses=errors(401, 403, 404, 413, 415, 422, 503),
)
async def save(lesson_id: int, request: Request, db: SessionDep, _: AdminUser):
    await run_in_threadpool(services.get_lesson_for_admin, db, lesson_id)
    await run_in_threadpool(db.close)
    content_type = request.headers.get("content-type", "").split(";", 1)[0]
    if content_type not in ("text/plain", "text/vtt"):
        raise ApiError(415, "unsupported-transcript-type", "Use plain text or WebVTT")
    raw = bytearray()
    async for piece in request.stream():
        if len(raw) + len(piece) > settings.transcript_max_kb * 1024:
            raise ApiError(413, "transcript-too-large", "Transcript exceeds the configured size limit")
        raw.extend(piece)
    try:
        text = raw.decode("utf-8-sig")
        cues = transcripts.chunks(text)
    except (UnicodeDecodeError, transcripts.InvalidTranscript) as error:
        detail = str(error) if isinstance(error, transcripts.InvalidTranscript) else "Use UTF-8 text"
        raise ApiError(422, "invalid-transcript", detail) from None
    try:
        vectors = await transcripts.create_vectors(cues)
    except AIUnavailable:
        raise ApiError(503, "ai-unavailable", "Transcript indexing is temporarily unavailable") from None
    count = await run_in_threadpool(transcripts.replace, db, lesson_id, text, cues, vectors)
    return TranscriptSaved(chunks=count)


@router.delete(
    "/lessons/{lesson_id}/transcript", status_code=204, summary="Delete a lesson transcript (admin)",
    responses=errors(401, 403, 404, 422),
)
def remove(lesson_id: int, db: SessionDep, _: AdminUser):
    transcripts.replace(db, lesson_id, None, [], [])
    return Response(status_code=204)


@router.post(
    "/lessons/{lesson_id}/ask", response_model=LessonAnswer, summary="Answer using the current lesson's transcript",
    responses=errors(401, 403, 404, 422, 429, 502, 503),
)
async def ask(lesson_id: int, data: Question, db: SessionDep, user: CurrentUser):
    await run_in_threadpool(services.get_lesson_for, db, user, lesson_id)
    limit_ai(user)
    await run_in_threadpool(db.close)
    try:
        overview = transcripts.is_overview_question(data.question)
        vector = [] if overview else (await embed([data.question]))[0]
        passages = await run_in_threadpool(transcripts.retrieve, db, lesson_id, vector, overview=overview)
        await run_in_threadpool(db.close)
        if not passages:
            return LessonAnswer(answer=NO_ANSWER, citations=[])
        if settings.ai_mode == "mock":
            return LessonAnswer(answer=passages[0]["content"], citations=[Citation.model_validate(passages[0])])
        draft = await structured("lesson.ask", LessonDraft, PROMPT, {"passages": passages}, {"question": data.question})
    except AIUnavailable:
        raise ApiError(503, "ai-unavailable", "Lesson answers are temporarily unavailable") from None
    except InvalidAIResponse:
        raise ApiError(502, "ai-bad-response", "The assistant could not produce a valid lesson answer") from None
    accepted = set(draft.chunk_indices)
    citations = [Citation.model_validate(row) for row in passages if row["chunk_index"] in accepted]
    return LessonAnswer(answer=draft.answer if citations else NO_ANSWER, citations=citations)
