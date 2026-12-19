"""Staff-side moderation of reviews: read the latest ones, handle what customers reported, remove what doesn't belong.

Same guard as the rest of /internal (a staff login or the internal key); removals and dismissals are audited.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit
from app.database import get_db
from app.deps import staff_actor
from app.models import Course, Review, ReviewReport

router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])


class ReviewRow(BaseModel):
    id: int
    course_id: int
    course_title: str
    rating: int
    author: str
    text: str | None
    created_at: datetime
    reports: int
    reasons: list[str]  # distinct reasons customers gave


class ReviewPage(BaseModel):
    items: list[ReviewRow]
    total: int
    reported: int  # reviews with at least one open report, whatever filter is on


@router.get("/reviews", response_model=ReviewPage)
def latest_reviews(
    reported_only: bool = False,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    counts = (
        db.query(ReviewReport.review_id.label("review_id"), func.count(ReviewReport.id).label("n"))
        .group_by(ReviewReport.review_id)
        .subquery()
    )
    query = (
        db.query(Review, Course.title, func.coalesce(counts.c.n, 0))
        .join(Course, Course.id == Review.course_id)
        .outerjoin(counts, counts.c.review_id == Review.id)
    )
    if reported_only:
        query = query.filter(counts.c.n.isnot(None))
    total = query.count()
    order = (func.coalesce(counts.c.n, 0).desc(), Review.id.desc()) if reported_only else (Review.id.desc(),)
    rows = query.order_by(*order).offset(offset).limit(limit).all()

    reasons: dict[int, list[str]] = {}
    for review_id, reason in (
        db.query(ReviewReport.review_id, ReviewReport.reason)
        .filter(ReviewReport.review_id.in_([r.id for r, _, _ in rows]))
        .distinct()
    ):
        reasons.setdefault(review_id, []).append(reason)

    return ReviewPage(
        total=total,
        reported=db.query(ReviewReport.review_id).distinct().count(),
        items=[
            ReviewRow(
                id=r.id,
                course_id=r.course_id,
                course_title=title,
                rating=r.rating,
                author=r.author,
                text=r.text,
                created_at=r.created_at,
                reports=int(n),
                reasons=sorted(reasons.get(r.id, [])),
            )
            for r, title, n in rows
        ],
    )


def _review_or_404(db: Session, review_id: int) -> Review:
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    return review


@router.post("/reviews/{review_id}/dismiss-reports", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_reports(review_id: int, db: Session = Depends(get_db), actor: str = Depends(staff_actor)):
    """The review stays: the reports about it are cleared."""
    review = _review_or_404(db, review_id)
    cleared = db.query(ReviewReport).filter(ReviewReport.review_id == review.id).delete()
    audit.record(db, actor, "review.dismiss_reports", f"review:{review.id}", f"{cleared} report(s) cleared")
    db.commit()


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_review(review_id: int, db: Session = Depends(get_db), actor: str = Depends(staff_actor)):
    review = _review_or_404(db, review_id)
    audit.record(
        db, actor, "review.remove", f"review:{review.id}", f"course {review.course_id}, {review.rating} stars by {review.author}"
    )
    db.query(ReviewReport).filter(ReviewReport.review_id == review.id).delete()
    db.delete(review)
    db.commit()
