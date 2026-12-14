"""Lesson administration and video delivery (VID-02–04; Table 5.1)."""

import logging
from os import fstat
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
from starlette.requests import ClientDisconnect

import services
import video_processing
import video_storage
from auth import AdminUser, CurrentUser, get_optional_user
from db import get_db
from models import Lesson, User
from problem import ApiError
from schemas import (
    CourseProgressOut,
    LessonAdmin,
    LessonDetail,
    LessonIn,
    LessonProgressIn,
    LessonPublic,
    LessonUpdate,
    errors,
)

router = APIRouter(tags=["lessons"])
SessionDep = Annotated[Session, Depends(get_db)]
log = logging.getLogger("api.video")


@router.get(
    "/courses/{course_id}/lessons",
    response_model=list[LessonAdmin | LessonPublic],
    summary="Lessons of a course: guests and students see ready lessons with public fields; admin sees all",
    responses=errors(404),
)
def list_lessons(
    course_id: str,
    db: SessionDep,
    user: Annotated[User | None, Depends(get_optional_user)],
):
    is_admin = user is not None and user.role == "admin"
    lessons = services.lessons_of_course(db, course_id, include_drafts=is_admin)
    model = LessonAdmin if is_admin else LessonPublic
    return [model.model_validate(lesson) for lesson in lessons]


@router.post(
    "/courses/{course_id}/lessons",
    response_model=LessonAdmin,
    status_code=201,
    summary="Create a draft lesson (admin); without position it goes last",
    responses=errors(401, 403, 404, 422),
)
def create_lesson(course_id: str, data: LessonIn, db: SessionDep, _: AdminUser):
    return services.create_lesson(db, course_id, data.model_dump())


@router.get(
    "/lessons/{lesson_id}",
    response_model=LessonDetail,
    summary="Lesson details: admin, enrolled students, or any signed-in user for a preview",
    responses=errors(401, 403, 404),
)
def get_lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    return services.get_lesson_for(db, user, lesson_id)


@router.put(
    "/lessons/{lesson_id}/progress",
    response_model=CourseProgressOut,
    summary="Mark or unmark a published lesson as completed (enrolled student)",
    responses=errors(401, 403, 404, 422),
)
def update_progress(lesson_id: int, data: LessonProgressIn, db: SessionDep, user: CurrentUser):
    return services.update_lesson_progress(db, user, lesson_id, data.completed)


@router.put(
    "/lessons/{lesson_id}",
    response_model=LessonAdmin,
    summary="Change title, description, duration, position or preview flag (admin)",
    responses=errors(401, 403, 404, 422),
)
def update_lesson(lesson_id: int, data: LessonUpdate, db: SessionDep, _: AdminUser):
    lesson = db.get(Lesson, lesson_id, with_for_update=True)
    if lesson is None:
        raise services.ServiceError("lesson-not-found")
    if lesson.has_video and "duration_seconds" in data.model_fields_set:
        raise RequestValidationError([{
            "loc": ("body", "durationSeconds"), "msg": "Duration is taken from the video file", "type": "value_error",
        }])
    return services.update_lesson(db, lesson_id, data.model_dump(exclude_none=True))


@router.delete(
    "/lessons/{lesson_id}",
    status_code=204,
    summary="Delete a lesson with its progress marks and its file (admin)",
    responses=errors(401, 403, 404),
)
def delete_lesson(lesson_id: int, db: SessionDep, _: AdminUser):
    services.delete_lesson(db, lesson_id)
    return Response(status_code=204)


@router.get(
    "/lessons/{lesson_id}/video",
    response_class=Response,
    summary="Stream a lesson video with optional single HTTP byte range",
    responses={
        **errors(401, 403, 404, 416, 422),
        200: {"description": "Whole video", "content": {"video/mp4": {}, "video/webm": {}}},
        206: {"description": "Partial video", "content": {"video/mp4": {}, "video/webm": {}}},
    },
    openapi_extra={"parameters": [{
        "name": "Range", "in": "header", "schema": {"type": "string"}, "example": "bytes=0-9",
    }]},
)
def stream_video(lesson_id: int, request: Request, db: SessionDep, user: CurrentUser):
    lesson = services.get_lesson_for(db, user, lesson_id)
    key, kind = lesson.video_key, lesson.video_type
    if not lesson.has_video or key is None or kind is None:
        raise ApiError(404, "video-not-found", "This lesson has no video")
    # Release the database connection before the client starts reading the stream.
    db.close()
    try:
        file = video_storage.path_for(key).open("rb")
    except (FileNotFoundError, IsADirectoryError, ValueError):
        log.warning("video file missing for lesson %s", lesson_id)
        raise ApiError(404, "video-not-found", "This lesson has no video") from None

    # Use the opened file's size: a concurrent replacement may remove its path.
    size = fstat(file.fileno()).st_size
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }
    start, end, status = 0, size - 1, 200
    ranges = request.headers.getlist("Range")
    if ranges:
        try:
            start, end = video_storage.byte_range(",".join(ranges), size)
        except ValueError:
            file.close()
            headers["Content-Range"] = f"bytes */{size}"
            raise ApiError(416, detail="Requested byte range is unsatisfiable", headers=headers) from None
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        status = 206

    length = end - start + 1
    headers["Content-Length"] = str(length)
    return StreamingResponse(
        video_storage.read_bytes(file, start, length),
        status_code=status,
        media_type=video_storage.MIME[kind],
        headers=headers,
        background=BackgroundTask(file.close),
    )


@router.put(
    "/lessons/{lesson_id}/video",
    response_model=LessonAdmin,
    summary="Upload or replace the video: the raw file is the request body (admin, MP4 or WebM)",
    responses=errors(401, 403, 404, 413, 415),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "video/mp4": {"schema": {"type": "string", "format": "binary"}},
                "video/webm": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
async def upload_video(lesson_id: int, request: Request, db: SessionDep, _: AdminUser):
    # SEC-14: AdminUser above is resolved before this line, so a guest gets 401 without the body being read.
    services.get_lesson_for_admin(db, lesson_id)
    limit = video_storage.max_bytes()
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise ApiError(413, "video-too-large", f"The file is larger than {limit // (1024 * 1024)} MB")
    try:
        key, kind, size = await video_storage.receive(request.stream(), limit)
    except video_storage.VideoTooLarge:
        raise ApiError(413, "video-too-large", f"The file is larger than {limit // (1024 * 1024)} MB") from None
    except video_storage.UnsupportedVideo:
        raise ApiError(415, "unsupported-video-type", "Only MP4 and WebM videos are accepted") from None
    except ClientDisconnect:
        log.info("upload aborted by the client")
        raise ApiError(400, "upload-aborted", "The upload was interrupted") from None
    log.info("video stored for lesson %s (%s, %d bytes)", lesson_id, kind, size)
    lesson = services.attach_video(db, lesson_id, key, kind, size)
    result = LessonAdmin.model_validate(lesson)
    video_processing.schedule(lesson_id, key, kind)
    return result
