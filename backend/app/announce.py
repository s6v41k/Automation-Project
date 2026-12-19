"""Telling customers who asked for it that a new course is out.

Only people who switched on "new course emails" (off by default) get one, each email carries a
one-click unsubscribe, and a course is announced once however often it is unpublished and published.
"""

import logging

from app.config import FRONTEND_URL
from app.database import SessionLocal
from app.email import send_new_course_email, send_safely
from app.models import Course, CourseStatus, User, utcnow_naive
from app.security import create_unsubscribe_token

logger = logging.getLogger(__name__)


def announce_course(course_id: int) -> int:
    """Email the subscribers about a live, not yet announced course. Runs after the publish request
    has been answered (its own database session). Returns how many emails were sent."""
    with SessionLocal() as db:
        course = db.get(Course, course_id)
        if not course or course.status != CourseStatus.live or course.announced_at is not None:
            return 0
        course.announced_at = utcnow_naive()  # claimed first, so a second publish can't send it again
        db.commit()
        recipients = [
            (u.id, u.email)
            for u in db.query(User).filter(User.email_new_courses.is_(True), User.email_verified.is_(True))
        ]
        link = f"{FRONTEND_URL}/courses/{course.id}"
        sent = 0
        for user_id, email in recipients:
            unsubscribe = f"{FRONTEND_URL}/unsubscribe?token={create_unsubscribe_token(user_id)}"
            if send_safely(
                send_new_course_email,
                email,
                course.title,
                course.level,
                course.total_duration or 0,
                link,
                unsubscribe,
            ):
                sent += 1
        logger.info("Announced course %s to %s of %s subscribers", course.id, sent, len(recipients))
        return sent
