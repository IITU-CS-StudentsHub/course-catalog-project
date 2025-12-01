"""Health check and public statistics."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from db import get_db
from models import Course, Enrollment
from schemas import CourseStats, HealthOut, errors

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_db)]


@router.get(
    "/health",
    response_model=HealthOut,
    tags=["system"],
    summary="Liveness and database availability",
    responses=errors(503),
)
def health(db: SessionDep):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ok"}


@router.get(
    "/stats/courses",
    response_model=list[CourseStats],
    tags=["courses"],
    summary="Number of enrolled students per course",
)
def course_stats(db: SessionDep):
    stmt = (
        select(Course.id.label("course_id"), func.count(Enrollment.id).label("enrolled"))
        .outerjoin(Course.enrollments)
        .group_by(Course.id)
        .order_by(func.count(Enrollment.id).desc(), Course.id)
    )
    return db.execute(stmt).all()
