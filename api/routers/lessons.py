"""Lessons and their video upload (VID-02, VID-03, SEC-14; Table 5.1)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from starlette.requests import ClientDisconnect

import services
import video_storage
from auth import AdminUser, CurrentUser, get_optional_user
from db import get_db
from models import User
from problem import ApiError
from schemas import LessonAdmin, LessonDetail, LessonIn, LessonPublic, errors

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
    "/lessons/{lesson_id}",
    response_model=LessonAdmin,
    summary="Change title, description, duration, position or preview flag (admin)",
    responses=errors(401, 403, 404, 422),
)
def update_lesson(lesson_id: int, data: LessonIn, db: SessionDep, _: AdminUser):
    return services.update_lesson(db, lesson_id, data.model_dump())


@router.delete(
    "/lessons/{lesson_id}",
    status_code=204,
    summary="Delete a lesson with its progress marks and its file (admin)",
    responses=errors(401, 403, 404),
)
def delete_lesson(lesson_id: int, db: SessionDep, _: AdminUser):
    services.delete_lesson(db, lesson_id)
    return Response(status_code=204)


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
    lesson = services.get_lesson_for_admin(db, lesson_id)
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
    log.info("video stored for lesson %s (%s, %d bytes)", lesson.id, kind, size)
    return services.attach_video(db, lesson, key, kind, size)
