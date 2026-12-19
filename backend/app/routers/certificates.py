"""Certificates of completion: claimed once every lesson of a course is done, checkable by anyone with the code."""

import logging
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from app.certificate_pdf import render_certificate_pdf, verification_url
from app.database import get_db
from app.deps import get_current_user
from app.email import send_certificate_email, send_safely
from app.models import Certificate, Course, CourseStatus, Lesson, LessonProgress, User
from app.rate_limit import check_rate_limit

logger = logging.getLogger(__name__)
router = APIRouter()

RATE_LIMIT_VERIFY = (60, 10 * 60)  # lookups / 10 min per client IP: codes can't be guessed by brute force


class ClaimIn(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _clean(cls, value: str) -> str:
        value = " ".join(value.split())
        if not 2 <= len(value) <= 80:
            raise ValueError("Enter the name for the certificate (2 to 80 characters)")
        if not all(ch.isprintable() for ch in value):
            raise ValueError("The name contains characters we can't print")
        return value


class CertificateOut(BaseModel):
    code: str
    course_id: int
    course_title: str
    name: str
    issued_at: datetime
    url: str


class VerifiedOut(BaseModel):
    name: str
    course_title: str
    issued_at: datetime


def _new_code() -> str:
    raw = secrets.token_hex(8).upper()
    return "-".join(raw[i : i + 4] for i in range(0, 16, 4))


def _out(certificate: Certificate, course: Course) -> CertificateOut:
    return CertificateOut(
        code=certificate.code,
        course_id=course.id,
        course_title=course.title,
        name=certificate.name,
        issued_at=certificate.issued_at,
        url=verification_url(certificate.code),
    )


@router.post("/courses/{course_id}/certificate", response_model=CertificateOut)
def claim_certificate(
    course_id: int,
    payload: ClaimIn,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == course_id, Course.status == CourseStatus.live).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    existing = db.query(Certificate).filter_by(user_id=user.id, course_id=course_id).first()
    if existing:  # claiming twice is harmless: you get the same certificate back
        return _out(existing, course)

    lesson_ids = [lesson_id for (lesson_id,) in db.query(Lesson.id).filter(Lesson.course_id == course_id)]
    done = (
        db.query(LessonProgress)
        .filter(
            LessonProgress.user_id == user.id,
            LessonProgress.lesson_id.in_(lesson_ids),
            LessonProgress.completed_at.isnot(None),
        )
        .count()
        if lesson_ids
        else 0
    )
    if not lesson_ids or done < len(lesson_ids):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Finish every lesson first ({done} of {len(lesson_ids)} done).",
        )

    certificate = Certificate(user_id=user.id, course_id=course_id, code=_new_code(), name=payload.name)
    db.add(certificate)
    db.commit()
    db.refresh(certificate)
    try:
        pdf = render_certificate_pdf(certificate, course, len(lesson_ids))
    except Exception:  # the certificate exists either way; the email just won't carry the PDF
        logger.exception("Could not render certificate %s", certificate.code)
        pdf = None
    send_safely(send_certificate_email, user.email, course.title, certificate.code, verification_url(certificate.code), pdf)
    response.status_code = status.HTTP_201_CREATED
    return _out(certificate, course)


@router.get("/me/certificates", response_model=list[CertificateOut])
def my_certificates(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Certificate, Course)
        .join(Course, Course.id == Certificate.course_id)
        .filter(Certificate.user_id == user.id)
        .order_by(Certificate.issued_at.desc())
        .all()
    )
    return [_out(cert, course) for cert, course in rows]


@router.get("/me/certificates/{code}/pdf")
def download_certificate(code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = (
        db.query(Certificate, Course)
        .join(Course, Course.id == Certificate.course_id)
        .filter(Certificate.code == code, Certificate.user_id == user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found")
    certificate, course = row
    lesson_count = db.query(Lesson).filter(Lesson.course_id == course.id).count()
    return Response(
        content=render_certificate_pdf(certificate, course, lesson_count),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="certificate-{certificate.code}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/certificates/{code}", response_model=VerifiedOut)
def verify_certificate(code: str, request: Request, db: Session = Depends(get_db)):
    """Public: what a certificate says, for whoever the holder shared the code with."""
    check_rate_limit(f"verify-cert:{request.client.host if request.client else 'unknown'}", *RATE_LIMIT_VERIFY)
    row = (
        db.query(Certificate, Course)
        .join(Course, Course.id == Certificate.course_id)
        .filter(Certificate.code == code.strip().upper())
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No certificate with this code")
    certificate, course = row
    return VerifiedOut(name=certificate.name, course_title=course.title, issued_at=certificate.issued_at)
