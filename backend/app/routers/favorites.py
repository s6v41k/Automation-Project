"""Saved courses ("favourites"), and the page-view counter."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Course, CourseStatus, Favorite, User
from app.rate_limit import check_rate_limit
from app.views import record_view

router = APIRouter()

RATE_LIMIT_VIEWS = (60, 10 * 60)  # counted views per client IP per 10 minutes


def _live_course(db: Session, course_id: int) -> Course:
    course = db.query(Course).filter(Course.id == course_id, Course.status == CourseStatus.live).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


@router.get("/me/favorites", response_model=list[int])
def my_favorites(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Ids of the saved courses that are still on sale, newest first."""
    rows = (
        db.query(Favorite.course_id)
        .join(Course, Course.id == Favorite.course_id)
        .filter(Favorite.user_id == user.id, Course.status == CourseStatus.live)
        .order_by(Favorite.id.desc())
        .all()
    )
    return [course_id for (course_id,) in rows]


@router.put("/courses/{course_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
def save_course(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _live_course(db, course_id)
    if not db.query(Favorite.id).filter(Favorite.user_id == user.id, Favorite.course_id == course_id).first():
        db.add(Favorite(user_id=user.id, course_id=course_id))
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/courses/{course_id}/favorite", status_code=status.HTTP_204_NO_CONTENT)
def unsave_course(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Favorite).filter(Favorite.user_id == user.id, Favorite.course_id == course_id).delete()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/courses/{course_id}/view", status_code=status.HTTP_204_NO_CONTENT)
def count_view(course_id: int, request: Request, db: Session = Depends(get_db)):
    """Called once per visit by the course page. Over the limit it still answers 204 but stops counting, so a
    script can't inflate a number (and a real visitor never sees an error for it)."""
    _live_course(db, course_id)
    try:
        check_rate_limit(f"view:{request.client.host if request.client else 'unknown'}", *RATE_LIMIT_VIEWS)
    except HTTPException:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    record_view(db, course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
