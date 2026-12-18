"""Watching courses: the lesson list, the player's data, and where a customer left off."""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import VIDEO_DIR
from app.database import get_db
from app.deps import get_current_user
from app.models import Course, CourseStatus, Lesson, LessonProgress, User, utcnow_naive
from app.security import create_video_token, decode_video_token

router = APIRouter()

MAX_POSITION_SECONDS = 24 * 60 * 60


class LessonOutline(BaseModel):
    id: int
    position: int
    title: str
    duration_seconds: int


class LessonOut(LessonOutline):
    course_id: int
    course_title: str
    summary: str | None
    video_url: str | None
    position_seconds: int
    completed: bool


class ProgressIn(BaseModel):
    position_seconds: int = Field(ge=0, le=MAX_POSITION_SECONDS)
    completed: bool | None = None  # None = leave as it is


class ProgressOut(BaseModel):
    lesson_id: int
    position_seconds: int
    completed: bool


class LearningItem(BaseModel):
    course_id: int
    title: str
    completed: int
    total: int
    continue_lesson_id: int


def _live_course(db: Session, course_id: int) -> Course:
    course = db.query(Course).filter(Course.id == course_id, Course.status == CourseStatus.live).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


def _require_access(user: User) -> None:
    # `active` is what the n8n lifecycle flips off once a plan has lapsed (after
    # the grace period), so it is the single source of truth for "may watch".
    if not user.active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="An active plan is required to watch")


def _progress_out(row: LessonProgress) -> ProgressOut:
    return ProgressOut(
        lesson_id=row.lesson_id, position_seconds=row.position_seconds, completed=row.completed_at is not None
    )


@router.get("/courses/{course_id}/lessons", response_model=list[LessonOutline])
def list_lessons(course_id: int, db: Session = Depends(get_db)):
    """The outline is public (it's what the course page advertises); the video
    files are not — see get_lesson."""
    _live_course(db, course_id)
    return db.query(Lesson).filter(Lesson.course_id == course_id).order_by(Lesson.position).all()


@router.get("/courses/{course_id}/lessons/{lesson_id}", response_model=LessonOut)
def get_lesson(
    course_id: int,
    lesson_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    course = _live_course(db, course_id)
    _require_access(user)
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.course_id == course_id).first()
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    row = db.query(LessonProgress).filter_by(user_id=user.id, lesson_id=lesson.id).first()
    return LessonOut(
        id=lesson.id,
        position=lesson.position,
        title=lesson.title,
        duration_seconds=lesson.duration_seconds,
        course_id=course.id,
        course_title=course.title,
        summary=lesson.summary,
        video_url=f"/lessons/{lesson.id}/video?token={create_video_token(user.id, lesson.id)}"
        if lesson.video_url
        else None,
        position_seconds=row.position_seconds if row else 0,
        completed=bool(row and row.completed_at),
    )


@router.get("/lessons/{lesson_id}/video")
def stream_video(lesson_id: int, token: str, db: Session = Depends(get_db)):
    """The player's <video src>. Authorised by the signed link from get_lesson, and
    re-checked here, so a lapsed plan or a retired course stops playback too."""
    user_id, token_lesson_id = decode_video_token(token)
    if token_lesson_id != lesson_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This link is for another lesson")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid link")
    _require_access(user)
    lesson = (
        db.query(Lesson)
        .join(Course, Course.id == Lesson.course_id)
        .filter(Lesson.id == lesson_id, Course.status == CourseStatus.live)
        .first()
    )
    if lesson is None or not lesson.video_url:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")

    source = lesson.video_url
    if source.startswith("/media/"):
        root = VIDEO_DIR.resolve()
        path = (root / source.removeprefix("/media/")).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video not found")
        # FileResponse answers Range requests, which is what lets the player seek.
        return FileResponse(path, headers={"Cache-Control": "private, no-store"})
    return RedirectResponse(source, status_code=status.HTTP_302_FOUND, headers={"Cache-Control": "private, no-store"})


@router.get("/me/courses/{course_id}/progress", response_model=list[ProgressOut])
def course_progress(course_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _live_course(db, course_id)
    rows = (
        db.query(LessonProgress)
        .join(Lesson, Lesson.id == LessonProgress.lesson_id)
        .filter(LessonProgress.user_id == user.id, Lesson.course_id == course_id)
        .all()
    )
    return [_progress_out(r) for r in rows]


@router.put("/lessons/{lesson_id}/progress", response_model=ProgressOut)
def save_progress(
    lesson_id: int,
    payload: ProgressIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_access(user)
    lesson = (
        db.query(Lesson)
        .join(Course, Course.id == Lesson.course_id)
        .filter(Lesson.id == lesson_id, Course.status == CourseStatus.live)
        .first()
    )
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    position = payload.position_seconds
    if lesson.duration_seconds:
        position = min(position, lesson.duration_seconds)

    row = db.query(LessonProgress).filter_by(user_id=user.id, lesson_id=lesson.id).first()
    if row is None:
        row = LessonProgress(user_id=user.id, lesson_id=lesson.id)
        db.add(row)
    row.position_seconds = position
    row.updated_at = utcnow_naive()
    if payload.completed is True and row.completed_at is None:
        row.completed_at = utcnow_naive()
    elif payload.completed is False:
        row.completed_at = None
    db.commit()
    db.refresh(row)
    return _progress_out(row)


@router.get("/me/learning", response_model=list[LearningItem])
def my_learning(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Courses the customer has started, most recent first, each with the lesson to continue with."""
    touched = (
        db.query(Lesson.course_id)
        .join(LessonProgress, LessonProgress.lesson_id == Lesson.id)
        .filter(LessonProgress.user_id == user.id)
        .group_by(Lesson.course_id)
        .all()
    )
    course_ids = [c for (c,) in touched]
    if not course_ids:
        return []

    rows = db.query(LessonProgress).filter(LessonProgress.user_id == user.id).all()
    done = {r.lesson_id for r in rows if r.completed_at is not None}
    last_touch = {r.lesson_id: r.updated_at for r in rows}

    items = []
    for course in db.query(Course).filter(Course.id.in_(course_ids), Course.status == CourseStatus.live):
        lessons = db.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()
        if not lessons:
            continue
        remaining = [lesson for lesson in lessons if lesson.id not in done]
        touched_at = max(last_touch[lesson.id] for lesson in lessons if lesson.id in last_touch)
        items.append(
            (
                touched_at,
                LearningItem(
                    course_id=course.id,
                    title=course.title,
                    completed=len(lessons) - len(remaining),
                    total=len(lessons),
                    continue_lesson_id=(remaining or lessons)[0].id,
                ),
            )
        )
    items.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in items[:6]]
