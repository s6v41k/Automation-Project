from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Course, CourseStatus
from app.related import related_courses
from app.reviews import rating_stats
from app.schemas import CourseOut
from app.views import view_totals

router = APIRouter()


@router.get("/courses/{course_id}/related", response_model=list[CourseOut])
def related(course_id: int, db: Session = Depends(get_db)):
    course = db.query(Course).filter(Course.id == course_id, Course.status == CourseStatus.live).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    picks = related_courses(db, course)
    ids = [c.id for c in picks]
    ratings, views = rating_stats(db, ids), view_totals(db, ids)
    result = []
    for pick in picks:
        out = CourseOut.model_validate(pick)
        out.rating_average, out.rating_count = ratings.get(pick.id, (None, 0))
        out.view_count = views.get(pick.id, 0)
        result.append(out)
    return result
