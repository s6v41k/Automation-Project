"""Send (or preview) the "carry on with your course" emails. For the automation to call daily, and for staff.

Sending is safe to repeat: a customer who was nudged is left alone for NUDGE_COOLDOWN_DAYS.
"""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit
from app.config import FRONTEND_URL, NUDGE_COOLDOWN_DAYS, NUDGE_IDLE_DAYS
from app.database import get_db
from app.deps import staff_actor
from app.email import send_continue_course_email, send_safely
from app.models import utcnow_naive
from app.nudges import find_nudges
from app.security import create_unsubscribe_token

router = APIRouter(prefix="/internal")


class NudgeItem(BaseModel):
    user_id: int
    email: str
    course_title: str
    completed: int
    total: int


class NudgeRun(BaseModel):
    dry_run: bool
    idle_days: int
    cooldown_days: int
    sent: int  # emails handed to the mail server (0 on a preview)
    failed: int
    items: list[NudgeItem]  # who is (or would be) emailed


@router.post("/reminders/continue", response_model=NudgeRun)
def send_continue_reminders(
    dry_run: bool = False,
    idle_days: int = Query(default=NUDGE_IDLE_DAYS, ge=1, le=60),
    db: Session = Depends(get_db),
    actor: str = Depends(staff_actor),
):
    nudges = find_nudges(db, idle_days)
    sent = failed = 0
    if not dry_run:
        for nudge in nudges:
            user = nudge.user
            ok = send_safely(
                send_continue_course_email,
                user.email,
                nudge.course.title,
                nudge.completed,
                nudge.total,
                f"{FRONTEND_URL}/courses/{nudge.course.id}/learn/{nudge.lesson_id}",
                f"{FRONTEND_URL}/unsubscribe?token={create_unsubscribe_token(user.id)}",
            )
            if ok:
                user.nudged_at = utcnow_naive()  # only on success: a failed one is tried again next run
                sent += 1
            else:
                failed += 1
        audit.record(db, actor, "reminders.continue", "customers", f"sent {sent}, failed {failed}")
        db.commit()
    return NudgeRun(
        dry_run=dry_run,
        idle_days=idle_days,
        cooldown_days=NUDGE_COOLDOWN_DAYS,
        sent=sent,
        failed=failed,
        items=[
            NudgeItem(user_id=n.user.id, email=n.user.email, course_title=n.course.title, completed=n.completed, total=n.total)
            for n in nudges
        ],
    )
