"""Page-view counts per course: a number per day, nothing about who looked."""

from datetime import date, timedelta

from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import CourseView


def view_totals(db: Session, course_ids: list[int]) -> dict[int, int]:
    if not course_ids:
        return {}
    rows = (
        db.query(CourseView.course_id, func.sum(CourseView.views))
        .filter(CourseView.course_id.in_(course_ids))
        .group_by(CourseView.course_id)
        .all()
    )
    return {course_id: int(total) for course_id, total in rows}


def recent_views(db: Session, course_ids: list[int], days: int = 7) -> dict[int, int]:
    if not course_ids:
        return {}
    since = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(CourseView.course_id, func.sum(CourseView.views))
        .filter(CourseView.course_id.in_(course_ids), CourseView.day >= since)
        .group_by(CourseView.course_id)
        .all()
    )
    return {course_id: int(total) for course_id, total in rows}


def record_view(db: Session, course_id: int) -> None:
    """Add one to today's count. An UPDATE first (atomic, so concurrent views don't lose counts);
    the first view of the day inserts the row, and if two race to do that, the loser updates."""
    today = date.today()
    bump = update(CourseView).where(CourseView.course_id == course_id, CourseView.day == today).values(views=CourseView.views + 1)
    if db.execute(bump).rowcount:
        db.commit()
        return
    try:
        db.add(CourseView(course_id=course_id, day=today, views=1))
        db.commit()
    except IntegrityError:
        db.rollback()
        db.execute(bump)
        db.commit()
