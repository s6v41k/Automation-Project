from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app import team
from app.config import RATE_LIMIT_LOGIN
from app.database import get_db
from app.deps import get_current_user
from app.email import send_account_deleted_email, send_safely
from app.models import (
    AuthToken,
    Certificate,
    Course,
    Favorite,
    Lesson,
    LessonProgress,
    Order,
    Review,
    ReviewReport,
    SupportTicket,
    TeamInvite,
    User,
    utcnow_naive,
)
from app.rate_limit import clear_attempts, ensure_not_limited, record_attempt
from app.schemas import (
    DeleteAccountRequest,
    MeOut,
    PreferencesRequest,
    StatusResponse,
    UnsubscribeRequest,
)
from app.security import decode_unsubscribe_token, verify_password

router = APIRouter()


def _tickets_of(db: Session, user: User):
    # Sent while logged in, or while logged out from the same address: same person.
    return db.query(SupportTicket).filter(
        or_(SupportTicket.user_id == user.id, func.lower(SupportTicket.email) == user.email.lower())
    )


def _team_export(db: Session, user: User) -> dict | None:
    """The team licence this person owns or belongs to, as far as it concerns them."""
    if user.team_owner_id:
        owner = db.get(User, user.team_owner_id)
        return {"role": "member", "owner_email": owner.email if owner else None}
    if not team.is_owner(db, user):
        return None
    return {
        "role": "owner",
        "members": [m.email for m in team.members_of(db, user)],
        "pending_invitations": [i.email for i in team.open_invites(db, user)],
    }


@router.get("/me/export")
def export_my_data(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything we hold about the logged-in user, as a download (GDPR Art. 15/20).

    Covers orders placed under this email before the account existed as well
    (the historical export has no user_id on them) — they're about the same
    person. Security tokens (verification/reset/login codes) aren't included:
    they're short-lived secrets, not data about the user.
    """
    orders = (
        db.query(Order)
        .filter(func.lower(Order.email) == user.email.lower())
        .order_by(Order.id)
        .all()
    )
    progress = (
        db.query(LessonProgress, Lesson)
        .join(Lesson, Lesson.id == LessonProgress.lesson_id)
        .filter(LessonProgress.user_id == user.id)
        .order_by(LessonProgress.id)
        .all()
    )
    certificates = (
        db.query(Certificate, Course)
        .join(Course, Course.id == Certificate.course_id)
        .filter(Certificate.user_id == user.id)
        .order_by(Certificate.id)
        .all()
    )
    tickets = _tickets_of(db, user).order_by(SupportTicket.id).all()
    response.headers["Content-Disposition"] = 'attachment; filename="loopcasts-data-export.json"'
    return {
        "exported_at": utcnow_naive().isoformat() + "Z",
        "account": {
            "email": user.email,
            "plan": user.product,
            "start_date": user.start_date.isoformat() if user.start_date else None,
            "end_date": user.end_date.isoformat() if user.end_date else None,
            "active": user.active,
            "email_verified": user.email_verified,
            "renewal_reminder_emails": user.email_reminders,
            "new_course_emails": user.email_new_courses,
            "course_nudge_emails": user.email_course_nudges,
            "invite_code": user.referral_code,
            "terms_accepted_at": user.terms_accepted_at.isoformat() + "Z" if user.terms_accepted_at else None,
            "terms_version": user.terms_version,
        },
        "learning_progress": [
            {
                "course_id": lesson.course_id,
                "lesson": lesson.title,
                "position_seconds": p.position_seconds,
                "completed_at": p.completed_at.isoformat() + "Z" if p.completed_at else None,
                "last_updated": p.updated_at.isoformat() + "Z",
            }
            for p, lesson in progress
        ],
        "certificates": [
            {"code": c.code, "course": course.title, "name_on_certificate": c.name, "issued_at": c.issued_at.isoformat() + "Z"}
            for c, course in certificates
        ],
        "team": _team_export(db, user),
        "saved_courses": [
            {"course_id": f.course_id, "saved_at": f.created_at.isoformat() + "Z"}
            for f in db.query(Favorite).filter(Favorite.user_id == user.id).order_by(Favorite.id)
        ],
        "reviews": [
            {
                "course_id": r.course_id,
                "rating": r.rating,
                "name_shown": r.author,
                "text": r.text,
                "written_at": r.created_at.isoformat() + "Z",
            }
            for r in db.query(Review).filter(Review.user_id == user.id).order_by(Review.id)
        ],
        "support_messages": [
            {
                "id": t.id,
                "sent_at": t.created_at.isoformat() + "Z",
                "subject": t.subject,
                "message": t.message,
                "via": t.source,
            }
            for t in tickets
        ],
        "orders": [
            {
                "id": o.id,
                "customer_name": o.customer_name,
                "company": o.company,
                "vat_number": o.vat_number,
                "country": o.country,
                "plan": o.product,
                "price_excl_vat": float(o.price),
                "order_date": o.order_date.isoformat(),
                "consent_given_at": o.consent_at.isoformat() + "Z" if o.consent_at else None,
                "invoices": [
                    {
                        "invoice_number": inv.invoice_number,
                        "invoice_date": inv.invoice_date.isoformat(),
                        "amount": float(inv.amount),
                        "vat_amount": float(inv.vat_amount),
                        "status": inv.status.value,
                        "payments": [
                            {
                                "date": t.date.isoformat(),
                                "counterparty": t.counterparty_name,
                                "amount": float(t.amount),
                                "remark": t.remark,
                            }
                            for t in inv.bank_transactions
                        ],
                    }
                    for inv in o.invoices
                ],
            }
            for o in orders
        ],
    }


@router.post("/me/delete", response_model=StatusResponse)
def delete_my_account(
    payload: DeleteAccountRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Erase the account and what's tied to it (GDPR Art. 17).

    Invoices and the orders behind them are *kept* but detached from the
    account: accounting/tax law obliges us to retain them, which is a lawful
    ground for keeping them despite an erasure request (Art. 17(3)(b)). The
    Privacy Policy says exactly this.
    """
    key = f"delete-account:{user.id}"
    ensure_not_limited(key, *RATE_LIMIT_LOGIN)
    if not verify_password(payload.password, user.password_hash):
        record_attempt(key, RATE_LIMIT_LOGIN[1])
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Password is incorrect")
    clear_attempts(key)

    email = user.email
    db.query(AuthToken).filter(AuthToken.user_id == user.id).delete()
    db.query(LessonProgress).filter(LessonProgress.user_id == user.id).delete()
    db.query(Certificate).filter(Certificate.user_id == user.id).delete()
    db.query(Favorite).filter(Favorite.user_id == user.id).delete()
    # reports they made, and reports about their own reviews, go with them
    db.query(ReviewReport).filter(ReviewReport.user_id == user.id).delete()
    own = db.query(Review.id).filter(Review.user_id == user.id)
    db.query(ReviewReport).filter(ReviewReport.review_id.in_(own)).delete(synchronize_session=False)
    db.query(Review).filter(Review.user_id == user.id).delete()
    _tickets_of(db, user).delete(synchronize_session=False)
    db.query(Order).filter(Order.user_id == user.id).update({"user_id": None})
    # orders their code discounted stay (they are invoices) but no longer point at them
    db.query(Order).filter(Order.referrer_id == user.id).update({"referrer_id": None})
    # A team licence ends with its owner's account: pending invitations go, and the
    # colleagues are no longer linked (they keep access until their end date).
    db.query(TeamInvite).filter(TeamInvite.owner_id == user.id).delete()
    db.query(User).filter(User.team_owner_id == user.id).update({"team_owner_id": None})
    db.delete(user)
    db.commit()

    send_safely(send_account_deleted_email, email)
    return StatusResponse()


@router.patch("/me/preferences", response_model=MeOut)
def update_preferences(
    payload: PreferencesRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if payload.email_reminders is not None:
        user.email_reminders = payload.email_reminders
    if payload.email_new_courses is not None:
        user.email_new_courses = payload.email_new_courses
    if payload.email_course_nudges is not None:
        user.email_course_nudges = payload.email_course_nudges
    db.commit()
    db.refresh(user)
    return user


@router.post("/unsubscribe", response_model=StatusResponse)
def unsubscribe(payload: UnsubscribeRequest, db: Session = Depends(get_db)):
    """Stop renewal-reminder emails, from the link at the bottom of one.

    Works without logging in (the token is the credential) and is a POST, so
    mail scanners that pre-fetch links can't unsubscribe people by accident.
    """
    user_id = decode_unsubscribe_token(payload.token)
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        user.email_reminders = False
        user.email_new_courses = False  # the link in any of our emails stops all of them
        user.email_course_nudges = False
        db.commit()
    return StatusResponse()
