"""Courses a visitor may want next: same level, shared words in the title, and what other people saved together."""

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Course, CourseStatus, Favorite

# words that say nothing about the topic
STOP_WORDS = {"with", "from", "that", "your", "into", "for", "the", "and", "zero", "basics", "practice", "people"}


def _words(title: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w) >= 3 and w not in STOP_WORDS}


def related_courses(db: Session, course: Course, limit: int = 3) -> list[Course]:
    others = db.query(Course).filter(Course.status == CourseStatus.live, Course.id != course.id).all()
    if not others:
        return []
    mine = _words(course.title)

    # how many customers saved both this course and each other one
    savers = select(Favorite.user_id).where(Favorite.course_id == course.id)
    together = dict(
        db.query(Favorite.course_id, func.count(Favorite.id))
        .filter(Favorite.user_id.in_(savers), Favorite.course_id != course.id)
        .group_by(Favorite.course_id)
        .all()
    )

    def score(other: Course) -> tuple:
        shared = len(mine & _words(other.title))
        return (
            (3 if other.level == course.level else 0) + 2 * shared + min(3, together.get(other.id, 0)),
            shared,
            -other.id,  # stable order for ties
        )

    ranked = sorted(others, key=score, reverse=True)
    return ranked[:limit]
