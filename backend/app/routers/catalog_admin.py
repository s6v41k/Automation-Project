"""Staff-side catalogue management: courses and their lessons.

Behind the same guard as the rest of /internal (a staff login or the internal key);
every change is written to the audit log. The course's video count and length are derived from its lessons, so the
catalogue can't disagree with what a customer actually gets.
"""

import logging
import secrets
from decimal import Decimal
from typing import Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit
from app.announce import announce_course
from app.config import MAX_VIDEO_MB, VIDEO_DIR
from app.database import get_db
from app.deps import admin_actor, staff_actor
from app.models import Course, CourseStatus, Lesson, LessonProgress
from app.views import recent_views, view_totals

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])

Level = Literal["beginner", "intermediate", "advanced"]


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def _check_video_url(value: str | None) -> str | None:
    """An http(s) URL, or /media/<file> for a file in the server's video folder."""
    value = _clean_text(value)
    if value is None:
        return None
    if not value.startswith(("https://", "http://", "/media/")):
        raise ValueError("Video URL must start with https:// or /media/")
    if any(ch.isspace() for ch in value):
        raise ValueError("Video URL can't contain spaces")
    if ".." in value.split("/"):
        raise ValueError("Video URL can't contain ..")
    return value


class CourseIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    level: Level
    price: Decimal = Field(ge=0, le=Decimal("9999.99"), max_digits=6, decimal_places=2)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Title is too short")
        return value


class CoursePatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    level: Level | None = None
    price: Decimal | None = Field(default=None, ge=0, le=Decimal("9999.99"), max_digits=6, decimal_places=2)
    status: CourseStatus | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Title is too short")
        return value


class CourseAdminOut(BaseModel):
    id: int
    title: str
    level: str
    price: float | None
    status: CourseStatus
    num_videos: int | None
    total_duration: int | None
    lesson_count: int
    views_total: int = 0
    views_7d: int = 0
    announcing: bool = False  # the first publication: subscribers are being emailed


class LessonIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    summary: str | None = Field(default=None, max_length=2000)
    duration_seconds: int = Field(ge=0, le=24 * 3600)
    video_url: str | None = Field(default=None, max_length=500)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Title can't be empty")
        return value

    @field_validator("summary")
    @classmethod
    def _summary(cls, value: str | None) -> str | None:
        return _clean_text(value)

    @field_validator("video_url")
    @classmethod
    def _video(cls, value: str | None) -> str | None:
        return _check_video_url(value)


class LessonPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    summary: str | None = Field(default=None, max_length=2000)
    duration_seconds: int | None = Field(default=None, ge=0, le=24 * 3600)
    video_url: str | None = Field(default=None, max_length=500)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else None

    @field_validator("summary")
    @classmethod
    def _summary(cls, value: str | None) -> str | None:
        return _clean_text(value)

    @field_validator("video_url")
    @classmethod
    def _video(cls, value: str | None) -> str | None:
        return _check_video_url(value)


class LessonAdminOut(BaseModel):
    id: int
    position: int
    title: str
    summary: str | None
    duration_seconds: int
    video_url: str | None

    model_config = {"from_attributes": True}


def _course_or_404(db: Session, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return course


def _changes(data: dict) -> str:
    """A short "field=value" summary for the audit log (long text is cut off)."""
    return ", ".join(f"{k}={str(getattr(v, 'value', v))[:60]}" for k, v in data.items())


def _lesson_or_404(db: Session, lesson_id: int) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    return lesson


def _lesson_stats(db: Session, course_id: int) -> tuple[int, int]:
    count, seconds = (
        db.query(func.count(Lesson.id), func.coalesce(func.sum(Lesson.duration_seconds), 0))
        .filter(Lesson.course_id == course_id)
        .one()
    )
    return int(count), int(seconds)


def _sync_totals(db: Session, course: Course) -> None:
    """Keep the catalogue numbers equal to what the lessons add up to."""
    count, seconds = _lesson_stats(db, course.id)
    course.num_videos = count
    course.total_duration = round(seconds / 60)


def _out(db: Session, course: Course) -> CourseAdminOut:
    count, _ = _lesson_stats(db, course.id)
    return CourseAdminOut(
        id=course.id,
        title=course.title,
        level=course.level,
        price=float(course.price) if course.price is not None else None,
        status=course.status,
        num_videos=course.num_videos,
        total_duration=course.total_duration,
        lesson_count=count,
        views_total=view_totals(db, [course.id]).get(course.id, 0),
        views_7d=recent_views(db, [course.id]).get(course.id, 0),
    )


@router.get("/courses", response_model=list[CourseAdminOut])
def list_all_courses(db: Session = Depends(get_db)):
    return [_out(db, c) for c in db.query(Course).order_by(Course.id).all()]


@router.post("/courses", response_model=CourseAdminOut, status_code=status.HTTP_201_CREATED)
def create_course(payload: CourseIn, db: Session = Depends(get_db), actor: str = Depends(admin_actor)):
    """New courses start as drafts: invisible to customers until published."""
    course = Course(
        title=payload.title, level=payload.level, price=payload.price, status=CourseStatus.draft
    )
    db.add(course)
    db.flush()
    audit.record(db, actor, "course.create", f"course:{course.id}", payload.title)
    db.commit()
    db.refresh(course)
    return _out(db, course)


@router.patch("/courses/{course_id}", response_model=CourseAdminOut)
def update_course(
    course_id: int,
    payload: CoursePatch,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    actor: str = Depends(admin_actor),
):
    course = _course_or_404(db, course_id)
    data = payload.model_dump(exclude_unset=True)
    for field in ("title", "level", "price", "status"):
        if field in data and data[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} can't be empty")
    if data.get("status") == CourseStatus.live:
        count, _ = _lesson_stats(db, course.id)
        if count == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Add at least one lesson before publishing"
            )
    for field, value in data.items():
        setattr(course, field, value)
    audit.record(db, actor, "course.update", f"course:{course.id}", _changes(data))
    announce = data.get("status") == CourseStatus.live and course.announced_at is None
    db.commit()
    db.refresh(course)
    if announce:
        background.add_task(announce_course, course.id)
    out = _out(db, course)
    out.announcing = announce
    return out


@router.get("/courses/{course_id}/lessons", response_model=list[LessonAdminOut])
def list_course_lessons(course_id: int, db: Session = Depends(get_db)):
    _course_or_404(db, course_id)
    return db.query(Lesson).filter(Lesson.course_id == course_id).order_by(Lesson.position).all()


@router.post("/courses/{course_id}/lessons", response_model=LessonAdminOut, status_code=status.HTTP_201_CREATED)
def add_lesson(
    course_id: int, payload: LessonIn, db: Session = Depends(get_db), actor: str = Depends(admin_actor)
):
    course = _course_or_404(db, course_id)
    last = db.query(func.max(Lesson.position)).filter(Lesson.course_id == course_id).scalar() or 0
    lesson = Lesson(
        course_id=course_id,
        position=last + 1,
        title=payload.title,
        summary=payload.summary,
        duration_seconds=payload.duration_seconds,
        video_url=payload.video_url,
    )
    db.add(lesson)
    db.flush()
    _sync_totals(db, course)
    audit.record(db, actor, "lesson.create", f"lesson:{lesson.id}", f"course {course_id}: {lesson.title}")
    db.commit()
    db.refresh(lesson)
    return lesson


@router.patch("/lessons/{lesson_id}", response_model=LessonAdminOut)
def update_lesson(
    lesson_id: int, payload: LessonPatch, db: Session = Depends(get_db), actor: str = Depends(admin_actor)
):
    lesson = _lesson_or_404(db, lesson_id)
    data = payload.model_dump(exclude_unset=True)
    if "title" in data and not data["title"]:
        raise HTTPException(status_code=422, detail="title can't be empty")
    if "duration_seconds" in data and data["duration_seconds"] is None:
        raise HTTPException(status_code=422, detail="duration_seconds can't be empty")
    old_video = lesson.video_url
    for field, value in data.items():
        setattr(lesson, field, value)
    db.flush()
    _sync_totals(db, _course_or_404(db, lesson.course_id))
    audit.record(db, actor, "lesson.update", f"lesson:{lesson.id}", _changes(data))
    db.commit()
    if "video_url" in data and data["video_url"] != old_video:
        _forget_upload(old_video)
    db.refresh(lesson)
    return lesson


# --- video upload ------------------------------------------------------------

UPLOAD_PREFIX = "lesson-"  # files we saved ourselves; anything else in the folder is never deleted
CHUNK = 1024 * 1024


def _video_extension(head: bytes) -> str | None:
    """What the first bytes say the file is: MP4/MOV (an 'ftyp' box) or WebM/Matroska."""
    if head[4:8] == b"ftyp":
        return ".mp4"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return ".webm"
    return None


def _forget_upload(url: str | None) -> None:
    """Delete the file behind a /media/ link we created, once nothing points at it any more."""
    if not url or not url.startswith(f"/media/{UPLOAD_PREFIX}"):
        return
    path = (VIDEO_DIR / url.removeprefix("/media/")).resolve()
    if path.parent == VIDEO_DIR.resolve() and path.is_file():
        path.unlink(missing_ok=True)


@router.post("/lessons/{lesson_id}/video", response_model=LessonAdminOut)
def upload_lesson_video(
    lesson_id: int,
    request: Request,
    file: UploadFile = File(...),
    duration_seconds: int | None = Form(default=None, ge=1, le=60 * 60 * 12),
    db: Session = Depends(get_db),
    actor: str = Depends(admin_actor),
):
    """Put a video file on the server and point the lesson at it. MP4 or WebM, checked by content,
    not by name. If the browser could read the length it sends it, so staff needn't type it."""
    lesson = _lesson_or_404(db, lesson_id)
    limit = MAX_VIDEO_MB * 1024 * 1024
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit + CHUNK:
        raise HTTPException(status_code=413, detail=f"That file is too big (the limit is {MAX_VIDEO_MB} MB)")

    head = file.file.read(16)
    extension = _video_extension(head)
    if extension is None:
        raise HTTPException(status_code=422, detail="That doesn't look like an MP4 or WebM video")
    file.file.seek(0)

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{UPLOAD_PREFIX}{lesson.id}-{secrets.token_hex(6)}{extension}"
    final = VIDEO_DIR / name
    partial = VIDEO_DIR / f"{name}.part"
    written = 0
    try:
        with partial.open("wb") as out:
            while chunk := file.file.read(CHUNK):
                written += len(chunk)
                if written > limit:
                    raise HTTPException(status_code=413, detail=f"That file is too big (the limit is {MAX_VIDEO_MB} MB)")
                out.write(chunk)
        partial.replace(final)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise

    old_video = lesson.video_url
    lesson.video_url = f"/media/{name}"
    if duration_seconds:
        lesson.duration_seconds = duration_seconds
        db.flush()
        _sync_totals(db, _course_or_404(db, lesson.course_id))
    audit.record(db, actor, "lesson.video", f"lesson:{lesson.id}", f"{name}, {written // (1024 * 1024)} MB")
    db.commit()
    _forget_upload(old_video)
    db.refresh(lesson)
    return lesson


@router.post("/lessons/{lesson_id}/move", response_model=list[LessonAdminOut])
def move_lesson(
    lesson_id: int,
    direction: Literal["up", "down"],
    db: Session = Depends(get_db),
    actor: str = Depends(admin_actor),
):
    """Swap with the neighbour. Positions are unique per course, so park one on 0 meanwhile."""
    lesson = _lesson_or_404(db, lesson_id)
    step = -1 if direction == "up" else 1
    neighbour = (
        db.query(Lesson)
        .filter(Lesson.course_id == lesson.course_id, Lesson.position == lesson.position + step)
        .first()
    )
    if neighbour:
        a, b = lesson.position, neighbour.position
        lesson.position = 0
        db.flush()
        neighbour.position = a
        db.flush()
        lesson.position = b
        audit.record(db, actor, "lesson.move", f"lesson:{lesson.id}", direction)
        db.commit()
    return db.query(Lesson).filter(Lesson.course_id == lesson.course_id).order_by(Lesson.position).all()


@router.delete("/lessons/{lesson_id}", response_model=list[LessonAdminOut])
def delete_lesson(lesson_id: int, db: Session = Depends(get_db), actor: str = Depends(admin_actor)):
    """Removes the lesson and every customer's progress on it, then closes the gap in the order."""
    lesson = _lesson_or_404(db, lesson_id)
    course = _course_or_404(db, lesson.course_id)
    if course.status == CourseStatus.live:
        count, _ = _lesson_stats(db, course.id)
        if count <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A published course needs at least one lesson. Unpublish it first.",
            )
    db.query(LessonProgress).filter(LessonProgress.lesson_id == lesson.id).delete()
    audit.record(db, actor, "lesson.delete", f"lesson:{lesson.id}", f"course {course.id}: {lesson.title}")
    video = lesson.video_url
    db.delete(lesson)
    db.flush()
    # Ascending, one at a time: each target position was just freed by the previous step.
    remaining = db.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()
    for wanted, item in enumerate(remaining, start=1):
        if item.position != wanted:
            item.position = wanted
            db.flush()
    _sync_totals(db, course)
    db.commit()
    _forget_upload(video)
    return db.query(Lesson).filter(Lesson.course_id == course.id).order_by(Lesson.position).all()
