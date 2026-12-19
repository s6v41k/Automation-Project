"""Staff-side moderation of reviews: read the latest ones, remove what doesn't belong.

Same guard as the rest of /internal (a staff login or the internal key); removals are audited.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit
from app.database import get_db
from app.deps import staff_actor
from app.models import Course, Review

router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])


class ReviewRow(BaseModel):
    id: int
    course_id: int
    course_title: str
    rating: int
    author: str
    text: str | None
    created_at: datetime


class ReviewPage(BaseModel):
    items: list[ReviewRow]
    total: int


@router.get("/reviews", response_model=ReviewPage)
def latest_reviews(
    limit: int = Query(default=10, ge=1, le=100), offset: int = Query(default=0, ge=0), db: Session = Depends(get_db)
):
    query = db.query(Review, Course.title).join(Course, Course.id == Review.course_id)
    total = query.count()
    rows = query.order_by(Review.id.desc()).offset(offset).limit(limit).all()
    return ReviewPage(
        total=total,
        items=[
            ReviewRow(
                id=r.id,
                course_id=r.course_id,
                course_title=title,
                rating=r.rating,
                author=r.author,
                text=r.text,
                created_at=r.created_at,
            )
            for r, title in rows
        ],
    )


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_review(review_id: int, db: Session = Depends(get_db), actor: str = Depends(staff_actor)):
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    audit.record(db, actor, "review.remove", f"review:{review.id}", f"course {review.course_id}, {review.rating} stars by {review.author}")
    db.delete(review)
    db.commit()
