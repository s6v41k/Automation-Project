"""Reviews of a course: public to read, written by customers who have started it."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import (
    Course,
    CourseStatus,
    Lesson,
    LessonProgress,
    Review,
    ReviewReport,
    User,
    utcnow_naive,
)
from app.rate_limit import check_rate_limit
from app.reviews import rating_stats

router = APIRouter()

RATE_LIMIT_REVIEW = (10, 60 * 60)  # writes per customer per hour
RATE_LIMIT_REPORT = (20, 60 * 60)  # reports per customer per hour
MAX_TEXT = 1000


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    author: str = Field(min_length=2, max_length=40)
    text: str | None = Field(default=None, max_length=MAX_TEXT)

    @field_validator("author")
    @classmethod
    def _author(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter the name to show next to your review")
        if "@" in value:
            raise ValueError("Please don't use an email address as your name: reviews are public")
        return value

    @field_validator("text")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        return value or None


class ReviewOut(BaseModel):
    id: int
    rating: int
    author: str
    text: str | None
    created_at: datetime


class ReviewsOut(BaseModel):
    average: float | None
    count: int
    histogram: dict[int, int]  # stars -> how many
    items: list[ReviewOut]


class MyReviewOut(BaseModel):
    can_review: bool
    review: ReviewOut | None


def _live_course(db: Session, course_id: int) -> Course:
    course = db.query(Course).filter(Course.id == course_id, Course.status == CourseStatus.live).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


def _has_started(db: Session, user: User, course_id: int) -> bool:
    return (
        db.query(LessonProgress.id)
        .join(Lesson, Lesson.id == LessonProgress.lesson_id)
        .filter(LessonProgress.user_id == user.id, Lesson.course_id == course_id)
        .first()
        is not None
    )


@router.get("/courses/{course_id}/reviews", response_model=ReviewsOut)
def list_reviews(
    course_id: int,
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    _live_course(db, course_id)
    stats = rating_stats(db, [course_id]).get(course_id)
    counts = dict(
        db.query(Review.rating, func.count(Review.id)).filter(Review.course_id == course_id).group_by(Review.rating).all()
    )
    items = (
        db.query(Review)
        .filter(Review.course_id == course_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return ReviewsOut(
        average=stats[0] if stats else None,
        count=stats[1] if stats else 0,
        histogram={stars: int(counts.get(stars, 0)) for stars in (5, 4, 3, 2, 1)},
        items=[ReviewOut.model_validate(r, from_attributes=True) for r in items],
    )


@router.get("/me/courses/{course_id}/review", response_model=MyReviewOut)
def my_review(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _live_course(db, course_id)
    review = db.query(Review).filter(Review.user_id == user.id, Review.course_id == course_id).first()
    return MyReviewOut(
        can_review=review is not None or _has_started(db, user, course_id),
        review=ReviewOut.model_validate(review, from_attributes=True) if review else None,
    )


@router.put("/courses/{course_id}/review", response_model=ReviewOut)
def write_review(
    course_id: int, payload: ReviewIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Create or change your review. Only someone who has watched part of the course can review it."""
    _live_course(db, course_id)
    check_rate_limit(f"review:{user.id}", *RATE_LIMIT_REVIEW)
    review = db.query(Review).filter(Review.user_id == user.id, Review.course_id == course_id).first()
    if review is None:
        if not _has_started(db, user, course_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Watch some of the course first, then tell others what you think"
            )
        review = Review(user_id=user.id, course_id=course_id)
        db.add(review)
    review.rating = payload.rating
    review.author = payload.author
    review.text = payload.text
    review.updated_at = utcnow_naive()
    db.commit()
    db.refresh(review)
    return ReviewOut.model_validate(review, from_attributes=True)


@router.delete("/courses/{course_id}/review", status_code=status.HTTP_204_NO_CONTENT)
def delete_review(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    review = db.query(Review).filter(Review.user_id == user.id, Review.course_id == course_id).first()
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="You haven't reviewed this course")
    db.query(ReviewReport).filter(ReviewReport.review_id == review.id).delete()
    db.delete(review)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


class ReportIn(BaseModel):
    reason: Literal["spam", "abuse", "off_topic", "other"]


@router.post("/reviews/{review_id}/report", status_code=status.HTTP_204_NO_CONTENT)
def report_review(
    review_id: int, payload: ReportIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Flag a review for staff. Reporting the same review twice is harmless; your own can't be reported."""
    check_rate_limit(f"review-report:{user.id}", *RATE_LIMIT_REPORT)
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    if review.user_id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That's your own review")
    already = db.query(ReviewReport.id).filter(ReviewReport.user_id == user.id, ReviewReport.review_id == review_id).first()
    if not already:
        db.add(ReviewReport(user_id=user.id, review_id=review_id, reason=payload.reason))
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
