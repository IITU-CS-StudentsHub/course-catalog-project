"""Bounded background video inspection and poster generation."""

import asyncio
import json
import logging
import math
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select, update

import services
import video_storage
from config import settings
from db import SessionLocal
from models import Lesson, LessonProgress

log = logging.getLogger("api.video")
CONTAINERS = {"mp4": "mov", "webm": "matroska"}
jobs: set[asyncio.Task] = set()
slots: asyncio.Semaphore | None = None


@dataclass(frozen=True)
class Metadata:
    duration: int
    codec: str


async def run(*args: str) -> bytes:
    process = await asyncio.create_subprocess_exec(
        *args, stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        stdout, _ = await process.communicate()
    except asyncio.CancelledError:
        with suppress(ProcessLookupError):
            process.kill()
        await process.communicate()
        raise
    if process.returncode:
        raise ValueError("media tool returned an error")
    return stdout


async def inspect(path: Path, kind: str, poster: Path) -> Metadata:
    container = CONTAINERS[kind]
    async with asyncio.timeout(settings.video_process_timeout_seconds):
        raw = await run(
            "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", container,
            "-select_streams", "v:0", "-show_entries", "format=duration:stream=codec_name,duration",
            "-of", "json", str(path),
        )
        report = json.loads(raw)
        stream = report["streams"][0]
        duration = float(report.get("format", {}).get("duration") or stream["duration"])
        if not math.isfinite(duration) or duration <= 0 or not stream.get("codec_name"):
            raise ValueError("invalid video metadata")
        await run(
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-protocol_whitelist", "file", "-f", container,
            "-ss", "1" if duration > 2 else "0", "-i", str(path), "-frames:v", "1",
            "-vf", "scale=640:640:force_original_aspect_ratio=decrease", "-threads", "1", str(poster),
        )
        if not poster.is_file() or poster.stat().st_size == 0:
            raise ValueError("no poster frame")
    return Metadata(min(21_600, math.ceil(duration)), stream["codec_name"])


def publish_result(lesson_id: int, key: str, poster_key: str, metadata: Metadata | None) -> bool:
    with SessionLocal() as db:
        lesson = db.get(Lesson, lesson_id, with_for_update=True)
        if lesson is None or lesson.video_key != key or lesson.video_status != "processing":
            return False
        if metadata:
            lesson.video_status = "ready"
            lesson.duration_seconds = metadata.duration
            lesson.video_codec = metadata.codec
            lesson.poster_key = poster_key
            db.execute(update(LessonProgress).where(
                LessonProgress.lesson_id == lesson_id, LessonProgress.position_seconds > metadata.duration,
            ).values(position_seconds=func.least(LessonProgress.position_seconds, metadata.duration)))
        else:
            lesson.video_status = "failed"
            lesson.video_key = lesson.video_type = lesson.video_size = lesson.video_codec = lesson.poster_key = None
        services.emit(db, "lesson.video_status", courseId=lesson.course_id, lessonId=lesson.id, status=lesson.video_status)
        services.emit(db, "course.updated", courseId=lesson.course_id)
        services.commit(db)
        return True


async def process(lesson_id: int, key: str, kind: str) -> None:
    poster_key = f"{key.rsplit('.', 1)[0]}.jpg"
    poster = video_storage.path_for(poster_key)
    temporary = poster.with_name(f".poster-{poster.name}")
    metadata = None
    try:
        async with slots:
            try:
                metadata = await inspect(video_storage.path_for(key), kind, temporary)
                temporary.replace(poster)
            except (OSError, ValueError, KeyError, IndexError, TypeError, TimeoutError) as error:
                metadata = None
                log.info("video processing failed for lesson %s (%s)", lesson_id, type(error).__name__)
            accepted = await asyncio.to_thread(publish_result, lesson_id, key, poster_key, metadata)
            if not accepted or metadata is None:
                video_storage.delete(poster_key)
                video_storage.delete(key)
    finally:
        temporary.unlink(missing_ok=True)


def schedule(lesson_id: int, key: str, kind: str) -> None:
    task = asyncio.create_task(process(lesson_id, key, kind))
    jobs.add(task)
    task.add_done_callback(finish_job)


def finish_job(task: asyncio.Task) -> None:
    jobs.discard(task)
    if not task.cancelled() and (error := task.exception()) is not None:
        log.error("video processing job was interrupted (%s)", type(error).__name__)


@asynccontextmanager
async def lifespan():
    global slots
    slots = asyncio.Semaphore(2)
    with SessionLocal() as db:
        pending = db.execute(select(Lesson.id, Lesson.video_key, Lesson.video_type).where(
            Lesson.video_status == "processing", Lesson.video_key.is_not(None), Lesson.video_type.is_not(None),
        )).all()
    for lesson_id, key, kind in pending:
        schedule(lesson_id, key, kind)
    try:
        yield
    finally:
        active = list(jobs)
        for task in active:
            task.cancel()
        await asyncio.gather(*active, return_exceptions=True)
        slots = None
