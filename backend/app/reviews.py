"""Course ratings: the numbers shown on cards and on the course page."""

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Review


def rating_stats(db: Session, course_ids: list[int]) -> dict[int, tuple[float, int]]:
    """{course id: (average rating, number of ratings)}; courses with none are absent."""
    if not course_ids:
        return {}
    rows = (
        db.query(Review.course_id, func.avg(Review.rating), func.count(Review.id))
        .filter(Review.course_id.in_(course_ids))
        .group_by(Review.course_id)
        .all()
    )
    return {course_id: (round(float(avg), 1), int(count)) for course_id, avg, count in rows}
