"""The current user, students and enrollments (FR-05, FR-06, SEC-01; Table 5.1)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

import services
from auth import AdminUser, CurrentUser
from db import get_db
from models import Course, Enrollment, Student
from schemas import (
    EnrollmentDetail,
    EnrollmentIn,
    EnrollmentOut,
    StudentIn,
    StudentOut,
    UserOut,
    errors,
)

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_db)]


@router.get(
    "/me",
    response_model=UserOut,
    tags=["auth"],
    summary="The signed-in user",
    responses=errors(401),
)
def read_me(user: CurrentUser, db: SessionDep):
    out = UserOut.model_validate(user)
    if user.student_id is not None:
        student = db.get(Student, user.student_id)
        out.name = student.name if student else None
    return out


def enrollment_details():
    return (
        select(
            Enrollment.id,
            Enrollment.course_id,
            Course.title.label("course_title"),
            Enrollment.student_id,
            Student.name.label("student_name"),
            Enrollment.enrolled_at,
        )
        .join(Enrollment.course)
        .join(Enrollment.student)
        .order_by(Enrollment.id)
    )


@router.post(
    "/enrollments",
    response_model=EnrollmentOut,
    status_code=201,
    tags=["enrollments"],
    summary="Enroll yourself (student) or any student (admin)",
    responses=errors(401, 404, 409, 422),
)
def create_enrollment(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    return services.enroll(db, user, data.course_id, data.student_id)


@router.delete(
    "/enrollments/{enrollment_id}",
    status_code=204,
    tags=["enrollments"],
    summary="Cancel an enrollment (owner or admin)",
    responses=errors(401, 404, 409),
)
def delete_enrollment(enrollment_id: int, db: SessionDep, user: CurrentUser):
    services.cancel_enrollment(db, user, enrollment_id)
    return Response(status_code=204)


@router.get(
    "/enrollments",
    response_model=list[EnrollmentDetail],
    tags=["enrollments"],
    summary="All enrollments (admin)",
    responses=errors(401, 403),
)
def list_enrollments(db: SessionDep, _: AdminUser):
    return db.execute(enrollment_details()).all()


@router.post(
    "/students",
    response_model=StudentOut,
    status_code=201,
    tags=["students"],
    summary="Create a student profile without an account (admin)",
    responses=errors(401, 403, 409, 422),
)
def create_student(data: StudentIn, db: SessionDep, _: AdminUser):
    return services.create_student(db, data.name, str(data.email))


@router.get(
    "/students/{student_id}",
    response_model=StudentOut,
    tags=["students"],
    summary="A student profile (owner or admin)",
    responses=errors(401, 404),
)
def get_student(student_id: int, db: SessionDep, user: CurrentUser):
    return services.get_student_for(db, user, student_id)


@router.get(
    "/students/{student_id}/enrollments",
    response_model=list[EnrollmentDetail],
    tags=["students"],
    summary="Enrollments of a student (owner or admin)",
    responses=errors(401, 404),
)
def list_student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    services.get_student_for(db, user, student_id)
    stmt = enrollment_details().where(Enrollment.student_id == student_id)
    return db.execute(stmt).all()
