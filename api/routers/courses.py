"""Catalog: public reads, likes and course management (FR-01, FR-02, FR-07)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import services
from auth import AdminUser, CurrentUser
from db import get_db
from models import Course
from schemas import CourseCreate, CourseOut, CourseUpdate, Level, SortOrder, errors

router = APIRouter(tags=["courses"])
SessionDep = Annotated[Session, Depends(get_db)]


def _row_out(row) -> CourseOut:
    course, enrolled, lessons_count, duration = row
    out = CourseOut.model_validate(course)
    out.enrolled_count, out.lessons_count, out.duration_seconds = enrolled, lessons_count, duration
    return out


def _course_out(db: Session, course: Course) -> CourseOut:
    row = db.execute(services.course_with_aggregates().where(Course.id == course.id)).one()
    return _row_out(row)


@router.get(
    "/courses",
    response_model=list[CourseOut],
    summary="List courses with filters, sorting and pagination",
    responses=errors(422),
)
def list_courses(
    db: SessionDep,
    response: Response,
    is_elective: bool | None = None,
    level: Level | None = None,
    q: Annotated[str | None, Query(min_length=2, max_length=100, description="Words in the title or description")] = None,
    sort: SortOrder = "popular",
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    filters = []
    if is_elective is not None:
        filters.append(Course.is_elective == is_elective)
    if level is not None:
        filters.append(Course.level == level)
    if q is not None:
        # A bound parameter (SEC-04); LIKE wildcards typed by the user are escaped.
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        filters.append(Course.title.ilike(pattern, escape="\\") | Course.description.ilike(pattern, escape="\\"))

    # Query 1: the total for X-Total-Count (API-02).
    total = db.scalar(select(func.count()).select_from(Course).where(*filters)) or 0
    response.headers["X-Total-Count"] = str(total)

    # Query 2: the page with enrolled / lessons / duration as correlated subqueries (API-05: no N+1).
    order = (Course.title, Course.id) if sort == "title" else (Course.likes.desc(), Course.id)
    stmt = (
        services.course_with_aggregates()
        .where(*filters)
        .order_by(*order)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    return [_row_out(row) for row in db.execute(stmt).all()]


@router.get(
    "/courses/{course_id}",
    response_model=CourseOut,
    summary="Get one course",
    responses=errors(404),
)
def get_course(course_id: str, db: SessionDep):
    row = db.execute(services.course_with_aggregates().where(Course.id == course_id)).one_or_none()
    if row is None:
        raise services.ServiceError("course-not-found")
    return _row_out(row)


@router.post(
    "/courses/{course_id}/like",
    response_model=CourseOut,
    summary="Like a course (the counter grows by one)",
    responses=errors(401, 404),
)
def like_course(course_id: str, db: SessionDep, _: CurrentUser):
    return _course_out(db, services.like_course(db, course_id))


@router.post(
    "/courses",
    response_model=CourseOut,
    status_code=201,
    summary="Create a course (admin)",
    responses=errors(401, 403, 409, 422),
)
def create_course(data: CourseCreate, db: SessionDep, _: AdminUser):
    course = services.create_course(db, data.model_dump())
    return _course_out(db, course)


@router.put(
    "/courses/{course_id}",
    response_model=CourseOut,
    summary="Update a course (admin); the id does not change",
    responses=errors(401, 403, 404, 422),
)
def update_course(course_id: str, data: CourseUpdate, db: SessionDep, _: AdminUser):
    course = services.update_course(db, course_id, data.model_dump())
    return _course_out(db, course)


@router.delete(
    "/courses/{course_id}",
    status_code=204,
    summary="Delete a course without enrollments (admin)",
    responses=errors(401, 403, 404, 409),
)
def delete_course(course_id: str, db: SessionDep, _: AdminUser):
    services.delete_course(db, course_id)
    return Response(status_code=204)
