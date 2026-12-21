"""Timed transcript parsing and lesson-scoped retrieval."""

import hashlib
import re
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

import services
from config import settings
from db import SessionLocal
from embeddings import embed, embedding_model
from models import Lesson, LessonTranscriptChunk

TIMESTAMP = re.compile(r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:\.(\d{3}))?")
PLAIN = re.compile(r"^\[([\d:.]+)\]\s*(.*)$")
OVERVIEW_QUERY = re.compile(
    r"(?:what\s+is\s+(?:this|the)\s+(?:lesson|video)\s+about"
    r"|what\s+(?:does|is)\s+(?:this|the)\s+(?:lesson|video)\s+(?:cover|discuss|teach|talk\s+about)"
    r"|\b(?:summarize|summary|overview|tl;dr|tldr)\b"
    r"|о\s+ч[её]м\s+(?:этот\s+|эта\s+|это\s+)?(?:урок|видео|лекци)"
    r"|что\s+(?:говорится|рассказывается|обсуждается|разбирается|изучается|есть)\s+(?:тут\s+|здесь\s+)?(?:в\s+|на\s+)?(?:этом\s+)?(?:видео|уроке|лекции)"
    r"|кратк(?:ое|ий)\s+(?:содержание|обзор|пересказ)"
    r"|главные\s+темы\s+(?:урока|видео))",
    re.IGNORECASE,
)


def is_overview_question(question: str) -> bool:
    return bool(OVERVIEW_QUERY.search(question))


class InvalidTranscript(ValueError):
    pass


@dataclass(frozen=True)
class Cue:
    start_seconds: int
    end_seconds: int
    content: str


def timestamp(value: str, *, round_up: bool = False) -> int:
    match = TIMESTAMP.fullmatch(value)
    if not match:
        raise InvalidTranscript("Use timestamps like 00:30 or 00:01:10.500")
    hours, minutes, seconds, ms = match.groups()
    if int(seconds) >= 60 or int(minutes) >= 60:
        raise InvalidTranscript("Minutes and seconds must be below 60")
    base = int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)
    return base + (1 if round_up and int(ms or 0) else 0)


def parse_vtt(text: str) -> list[Cue]:
    cues = []
    for block in re.split(r"\n\s*\n", text)[1:]:
        lines = block.strip().splitlines()
        if not lines or lines[0].startswith(("NOTE", "STYLE", "REGION")):
            continue
        index = 0 if "-->" in lines[0] else 1
        if index >= len(lines) or "-->" not in lines[index] or index + 1 >= len(lines):
            raise InvalidTranscript("Each WebVTT cue needs a start, an end and text")
        left, right = lines[index].split("-->", 1)
        start, end = timestamp(left.strip()), timestamp(right.strip().split(" ", 1)[0], round_up=True)
        if end < start:
            raise InvalidTranscript("A cue ends before it starts")
        cues.append(Cue(start, end, " ".join(lines[index + 1:])))
    return cues


def parse_plain(text: str) -> list[Cue]:
    entries: list[tuple[int, list[str]]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        match = PLAIN.fullmatch(line.strip())
        if match:
            entries.append((timestamp(match[1]), [match[2]]))
        elif entries:
            entries[-1][1].append(line.strip())
        else:
            raise InvalidTranscript("Start each section with a timestamp, for example [00:30]")
    return [
        Cue(start, min(start + 30, entries[index + 1][0]) if index + 1 < len(entries) else start + 30,
            " ".join(lines).strip())
        for index, (start, lines) in enumerate(entries)
    ]


def chunks(text: str) -> list[Cue]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if "\x00" in text:
        raise InvalidTranscript("Transcript must contain plain text")
    cues = parse_vtt(text) if text.startswith("WEBVTT") else parse_plain(text)
    if not cues or any(not cue.content.strip() for cue in cues):
        raise InvalidTranscript("Add at least one timestamped passage with text")
    result: list[Cue] = []
    previous_start = -1
    for cue in cues:
        if cue.start_seconds < previous_start or cue.end_seconds > 21_600:
            raise InvalidTranscript("Use ascending timecodes within six hours")
        previous_start = cue.start_seconds
        for offset in range(0, len(cue.content), 2000):
            segment = cue.content[offset:offset + 2000]
            previous = result[-1] if result else None
            if previous and cue.end_seconds - previous.start_seconds <= 60 and len(previous.content) + len(segment) < 2000:
                result[-1] = Cue(previous.start_seconds, max(previous.end_seconds, cue.end_seconds),
                                 previous.content + " " + segment)
            else:
                result.append(Cue(cue.start_seconds, cue.end_seconds, segment))
    return result


async def create_vectors(cues: list[Cue]) -> list[list[float]]:
    vectors = []
    for offset in range(0, len(cues), 32):
        vectors.extend(await embed([cue.content for cue in cues[offset:offset + 32]]))
    return vectors


def replace(db: Session, lesson_id: int, text: str | None, cues: list[Cue], vectors: list[list[float]]) -> int:
    lesson = db.get(Lesson, lesson_id, populate_existing=True, with_for_update=True)
    if lesson is None:
        raise services.ServiceError("lesson-not-found")
    lesson.transcript_text = text
    db.execute(delete(LessonTranscriptChunk).where(LessonTranscriptChunk.lesson_id == lesson_id))
    db.add_all(
        LessonTranscriptChunk(
            lesson_id=lesson_id, chunk_index=index, start_seconds=cue.start_seconds, end_seconds=cue.end_seconds,
            content=cue.content, model=embedding_model(),
            content_hash=hashlib.sha256(cue.content.encode()).hexdigest(), embedding=vector,
        )
        for index, (cue, vector) in enumerate(zip(cues, vectors, strict=True))
    )
    services.commit(db)
    return len(cues)


def retrieve(db: Session, lesson_id: int, vector: list[float], *, overview: bool = False) -> list[dict]:
    chunk = LessonTranscriptChunk
    if overview:
        rows = db.execute(
            select(chunk.chunk_index, chunk.start_seconds, chunk.end_seconds, chunk.content)
            .where(chunk.lesson_id == lesson_id, chunk.model == embedding_model())
            .order_by(chunk.chunk_index).limit(4),
        ).mappings()
        return [dict(row) for row in rows]
    if not any(vector):
        return []
    distance = chunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(chunk.chunk_index, chunk.start_seconds, chunk.end_seconds, chunk.content)
        .where(chunk.lesson_id == lesson_id, chunk.model == embedding_model(), distance <= 1 - settings.search_min_score)
        .order_by(distance, chunk.chunk_index).limit(4),
    ).mappings()
    return [dict(row) for row in rows]


async def reindex_all() -> int:
    model = embedding_model()
    with SessionLocal() as db:
        lessons = db.execute(
            select(Lesson.id, Lesson.transcript_text).where(Lesson.transcript_text.is_not(None))
        ).all()
        indexed_counts = dict(
            db.execute(
                select(LessonTranscriptChunk.lesson_id, func.count())
                .where(LessonTranscriptChunk.model == model)
                .group_by(LessonTranscriptChunk.lesson_id)
            ).all()
        )
    pending = [(lesson_id, text) for lesson_id, text in lessons if text and indexed_counts.get(lesson_id, 0) == 0]
    count = 0
    for lesson_id, text in pending:
        try:
            cues = chunks(text)
        except InvalidTranscript:
            continue
        vectors = await create_vectors(cues)
        with SessionLocal() as db:
            lesson = db.get(Lesson, lesson_id)
            if lesson is None or lesson.transcript_text != text:
                continue
            replace(db, lesson_id, text, cues, vectors)
            count += 1
    return count
