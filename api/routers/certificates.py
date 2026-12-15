"""Claiming, verifying, downloading and revoking certificates."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import certificate_service
import services
from auth import AdminUser, CurrentUser
from db import get_db
from models import Certificate
from pdf_service import render_certificate
from problem import ApiError
from schemas import CamelModel, errors

router = APIRouter(tags=["certificates"])
SessionDep = Annotated[Session, Depends(get_db)]


class CertificateOut(CamelModel):
    student_name: str
    course_title: str
    issued_at: datetime


class CertificateRecord(CertificateOut):
    code: str
    course_id: str | None


class AdminCertificate(CertificateRecord):
    revoked_at: datetime | None


def public_record(db: Session, code: str) -> Certificate:
    row = db.scalar(select(Certificate).where(Certificate.code == code, Certificate.revoked_at.is_(None)))
    if row is None:
        raise ApiError(404, "certificate-not-found", "Certificate not found")
    return row


@router.post(
    "/courses/{course_id}/certificate", response_model=CertificateRecord,
    summary="Claim the certificate for a completed course",
    responses={**errors(401, 403, 404, 409), 201: {"model": CertificateRecord}},
)
def claim(course_id: str, db: SessionDep, user: CurrentUser, response: Response):
    services.get_course(db, course_id)
    if user.student_id is None or services.enrollment_id_for(db, user, course_id, exclusive=True) is None:
        raise services.ServiceError("not-enrolled", "Enroll in the course to claim a certificate")
    row = certificate_service.for_enrollment(db, user.student_id, course_id)
    if row:
        if row.revoked_at is not None:
            raise ApiError(409, "certificate-revoked", "This certificate was revoked")
        return row
    if services.enrolled_course_progress(db, course_id, user.student_id).percent != 100:
        raise ApiError(409, "course-not-completed", "Complete all published lessons before claiming a certificate")
    row = certificate_service.issue(db, user.student_id, course_id)
    services.commit(db)
    response.status_code = 201
    return row


@router.get(
    "/certificates/me", response_model=list[CertificateRecord],
    summary="List the student's active certificates", responses=errors(401, 403),
)
def mine(db: SessionDep, user: CurrentUser):
    if user.student_id is None:
        raise services.ServiceError("student-profile-required")
    return db.scalars(
        select(Certificate).where(Certificate.student_id == user.student_id, Certificate.revoked_at.is_(None))
        .order_by(Certificate.issued_at.desc(), Certificate.id),
    ).all()


@router.get(
    "/certificates/{code}", response_model=CertificateOut,
    summary="Verify a public certificate by its code", responses=errors(404),
)
def verify(code: str, db: SessionDep, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return public_record(db, code)


@router.get(
    "/certificates/{code}/pdf", response_class=Response, summary="Download an active certificate as PDF",
    responses={**errors(404), 200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}},
)
def download(code: str, db: SessionDep):
    pdf = render_certificate(public_record(db, code))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="certificate.pdf"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
    })


@router.get(
    "/admin/certificates", response_model=list[AdminCertificate],
    summary="List certificates for moderation (admin)", responses=errors(401, 403),
)
def all_certificates(db: SessionDep, _: AdminUser):
    return db.scalars(select(Certificate).order_by(Certificate.issued_at.desc(), Certificate.id)).all()


@router.post(
    "/admin/certificates/{code}/revoke", response_model=AdminCertificate,
    summary="Revoke a certificate permanently (admin)", responses=errors(401, 403, 404),
)
def revoke(code: str, db: SessionDep, _: AdminUser):
    row = db.scalar(select(Certificate).where(Certificate.code == code).with_for_update())
    if row is None:
        raise ApiError(404, "certificate-not-found", "Certificate not found")
    if row.revoked_at is None:
        row.revoked_at = func.now()
        services.commit(db)
    return row
