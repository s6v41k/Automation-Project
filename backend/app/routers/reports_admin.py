"""Weekly business digest for the admin: totals only, never a customer's name or email.

The n8n workflow "Weekly Digest" calls this every Monday and mails the numbers (with a short AI-written
paragraph on top). Admin only, because it holds revenue.
"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import audit
from app.credit_note_pdf import credit_amounts
from app.database import get_db
from app.deps import admin_actor
from app.models import (
    Course,
    CourseView,
    Invoice,
    InvoiceStatus,
    Lesson,
    LessonProgress,
    Order,
    SupportTicket,
    User,
)

router = APIRouter(prefix="/internal")

TOP_COURSES = 3


class Revenue(BaseModel):
    invoices: int
    net: float
    vat: float
    total: float


class Refunds(BaseModel):
    count: int
    total: float


class TopCourse(BaseModel):
    title: str
    views: int
    lessons_completed: int


class WeeklyReport(BaseModel):
    period_start: date  # first day included
    period_end: date  # last day included
    revenue: Revenue
    refunds: Refunds
    net_after_refunds: float
    new_signups: int
    new_paid_plans: dict[str, int]  # plan -> how many were bought
    active_customers: int  # an account with a plan that is still running today
    support_tickets: int
    top_courses: list[TopCourse]


def _midnight(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time())


@router.get("/reports/weekly", response_model=WeeklyReport)
def weekly_report(
    days: int = Query(7, ge=1, le=92, description="How many days back, ending yesterday"),
    db: Session = Depends(get_db),
    actor: str = Depends(admin_actor),
):
    end = date.today()  # exclusive: today is not over yet
    start = end - timedelta(days=days)

    paid = (
        db.query(Invoice)
        .filter(Invoice.status == InvoiceStatus.paid, Invoice.invoice_date >= start, Invoice.invoice_date < end)
        .all()
    )
    net = round(sum(float(i.amount) for i in paid), 2)
    vat = round(sum(float(i.vat_amount) for i in paid), 2)

    refunded = (
        db.query(Invoice)
        .filter(Invoice.refunded_at.isnot(None), Invoice.refunded_at >= _midnight(start), Invoice.refunded_at < _midnight(end))
        .all()
    )
    refund_total = round(sum(credit_amounts(i)[2] for i in refunded), 2)

    plans: dict[str, int] = {}
    for product, count in (
        db.query(Order.product, func.count(Order.id))
        .join(Invoice, Invoice.order_id == Order.id)
        .filter(Invoice.status == InvoiceStatus.paid, Invoice.invoice_date >= start, Invoice.invoice_date < end)
        .group_by(Order.product)
    ):
        plans[product] = count

    signups = (
        db.query(func.count(User.id))
        .filter(User.terms_accepted_at >= _midnight(start), User.terms_accepted_at < _midnight(end))
        .scalar()
    )
    active = db.query(func.count(User.id)).filter(User.active.is_(True), User.end_date >= end).scalar()

    tickets = (
        db.query(func.count(SupportTicket.id))
        .filter(SupportTicket.created_at >= _midnight(start), SupportTicket.created_at < _midnight(end))
        .scalar()
    )

    views = dict(
        db.query(CourseView.course_id, func.sum(CourseView.views))
        .filter(CourseView.day >= start, CourseView.day < end)
        .group_by(CourseView.course_id)
        .all()
    )
    done = dict(
        db.query(Lesson.course_id, func.count(LessonProgress.id))
        .join(LessonProgress, LessonProgress.lesson_id == Lesson.id)
        .filter(LessonProgress.completed_at >= _midnight(start), LessonProgress.completed_at < _midnight(end))
        .group_by(Lesson.course_id)
        .all()
    )
    ranked = sorted(set(views) | set(done), key=lambda cid: (-int(views.get(cid, 0)), -int(done.get(cid, 0)), cid))[:TOP_COURSES]
    titles = {c.id: c.title for c in db.query(Course).filter(Course.id.in_(ranked)).all()} if ranked else {}
    top = [
        TopCourse(title=titles.get(cid, f"Course {cid}"), views=int(views.get(cid, 0)), lessons_completed=int(done.get(cid, 0)))
        for cid in ranked
    ]

    audit.record(db, actor, "report.weekly", f"{start}..{end - timedelta(days=1)}", f"{len(paid)} invoices, {len(refunded)} refunds")
    db.commit()
    return WeeklyReport(
        period_start=start,
        period_end=end - timedelta(days=1),
        revenue=Revenue(invoices=len(paid), net=net, vat=vat, total=round(net + vat, 2)),
        refunds=Refunds(count=len(refunded), total=refund_total),
        net_after_refunds=round(net + vat - refund_total, 2),
        new_signups=int(signups or 0),
        new_paid_plans=plans,
        active_customers=int(active or 0),
        support_tickets=int(tickets or 0),
        top_courses=top,
    )
