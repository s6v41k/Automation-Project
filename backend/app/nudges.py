"""Who should get a "carry on with your course" email today."""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.config import NUDGE_COOLDOWN_DAYS, NUDGE_GIVE_UP_DAYS, NUDGE_IDLE_DAYS
from app.models import Course, CourseStatus, Lesson, LessonProgress, User, utcnow_naive


@dataclass
class Nudge:
    user: User
    course: Course
    completed: int
    total: int
    lesson_id: int  # the lesson to open: the first one not finished


def find_nudges(db: Session, idle_days: int = NUDGE_IDLE_DAYS) -> list[Nudge]:
    """One nudge per customer at most: their most recently touched unfinished course.

    Needs a live plan, a verified address and reminders switched on; the customer must not
    have been nudged within the cooldown. A course counts as idle when nothing in it was
    touched for `idle_days`, and as abandoned (left alone) after NUDGE_GIVE_UP_DAYS.
    """
    now = utcnow_naive()
    idle_before = now - timedelta(days=idle_days)
    give_up_before = now - timedelta(days=NUDGE_GIVE_UP_DAYS)

    users = {
        u.id: u
        for u in db.query(User).filter(
            User.active.is_(True),
            User.email_verified.is_(True),
            User.email_course_nudges.is_(True),
            User.end_date.isnot(None),
            User.end_date >= date.today(),
            (User.nudged_at.is_(None)) | (User.nudged_at < now - timedelta(days=NUDGE_COOLDOWN_DAYS)),
        )
    }
    if not users:
        return []

    progress = (
        db.query(LessonProgress, Lesson.course_id)
        .join(Lesson, Lesson.id == LessonProgress.lesson_id)
        .filter(LessonProgress.user_id.in_(users))
        .all()
    )
    by_user_course: dict[tuple[int, int], list[LessonProgress]] = {}
    for row, course_id in progress:
        by_user_course.setdefault((row.user_id, course_id), []).append(row)

    live = {c.id: c for c in db.query(Course).filter(Course.status == CourseStatus.live)}
    lessons_of: dict[int, list[Lesson]] = {}
    for lesson in db.query(Lesson).filter(Lesson.course_id.in_({c for _, c in by_user_course} & set(live))).order_by(Lesson.position):
        lessons_of.setdefault(lesson.course_id, []).append(lesson)

    best: dict[int, tuple] = {}  # user id -> (last touched, Nudge)
    for (user_id, course_id), rows in by_user_course.items():
        lessons = lessons_of.get(course_id)
        if course_id not in live or not lessons:
            continue
        touched = max(r.updated_at for r in rows)
        if not give_up_before < touched <= idle_before:
            continue
        done = {r.lesson_id for r in rows if r.completed_at is not None}
        remaining = [lesson for lesson in lessons if lesson.id not in done]
        if not remaining:
            continue  # finished: a certificate email is what they got
        nudge = Nudge(users[user_id], live[course_id], len(lessons) - len(remaining), len(lessons), remaining[0].id)
        if user_id not in best or touched > best[user_id][0]:
            best[user_id] = (touched, nudge)
    return [nudge for _, nudge in sorted(best.values(), key=lambda pair: pair[0])]
