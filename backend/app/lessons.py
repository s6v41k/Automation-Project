"""Generate lessons for courses that have none yet.

The catalogue export only says how many videos a course has and how long they
run in total, so the lessons are derived from those two numbers: same count,
same total duration, with a standard outline. Real titles and video files are
content the customer supplies; this gives them (and the demo) a working
structure to replace.

Idempotent: courses that already have lessons are left alone.
Run on an existing database with `python -m app.lessons`.
"""

import random

from sqlalchemy.orm import Session

from app.config import DEMO_VIDEO_URL
from app.database import SessionLocal
from app.migrate import upgrade_database
from app.models import Course, CourseStatus, Lesson

OUTLINE = [
    ("Welcome and what you'll build", "What this course covers, what you need before you start, and the end result."),
    ("The core concepts", "The few ideas everything else builds on, explained with small examples."),
    ("Setting up your environment", "Install and configure the tools so every later lesson works the same on your machine."),
    ("Your first working example", "Build the smallest useful version end to end before adding anything."),
    ("Working with real data", "Feed it realistic input and handle the messy cases that show up straight away."),
    ("Making it reliable", "Validation, retries and clear failures, so problems are visible instead of silent."),
    ("Testing what you built", "A quick way to check it works, and to keep checking after you change it."),
    ("Putting it together", "Combine the pieces from the earlier lessons into one complete solution."),
    ("Common mistakes and fixes", "The traps most people fall into, and how to recognise them early."),
    ("Taking it further", "Extensions, variations and where to go from here."),
]
CLOSING = ("Recap and next steps", "What you learned, a checklist to keep, and suggested follow-up courses.")


def _titles(count: int) -> list[tuple[str, str]]:
    if count <= 0:
        return []
    if count == 1:
        return [OUTLINE[0]]
    body = OUTLINE[: count - 1]
    extra = [(f"Deeper dive, part {n}", "A closer look at one area, with a worked example.") for n in range(1, count - len(body))]
    return body + extra + [CLOSING]


def _durations(course_id: int, count: int, total_minutes: int | None) -> list[int]:
    """Split the course's total length across its lessons, reproducibly."""
    total = (total_minutes or count * 8) * 60
    rng = random.Random(course_id)
    weights = [rng.uniform(0.7, 1.3) for _ in range(count)]
    scale = total / sum(weights)
    seconds = [max(60, round(w * scale)) for w in weights]
    seconds[-1] = max(60, total - sum(seconds[:-1]))
    return seconds


def ensure_lessons(db: Session) -> int:
    """Create lessons for live courses that have none. Returns how many courses were filled."""
    filled = 0
    courses = db.query(Course).filter(Course.status == CourseStatus.live).all()
    for course in courses:
        if db.query(Lesson.id).filter(Lesson.course_id == course.id).first():
            continue
        count = course.num_videos or 0
        outline = _titles(count)
        for position, ((title, summary), seconds) in enumerate(
            zip(outline, _durations(course.id, count, course.total_duration), strict=True), start=1
        ):
            db.add(
                Lesson(
                    course_id=course.id,
                    position=position,
                    title=title,
                    summary=summary,
                    duration_seconds=seconds,
                    video_url=DEMO_VIDEO_URL or None,
                )
            )
        filled += 1
    db.commit()
    return filled


if __name__ == "__main__":
    upgrade_database()
    with SessionLocal() as session:
        print(f"[lessons] created lessons for {ensure_lessons(session)} courses")
