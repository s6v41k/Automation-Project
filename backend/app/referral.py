"""Referral programme: a customer's personal code gives a friend REFERRAL_PERCENT_OFF on their
first plan, and once that plan is paid the customer gets REFERRAL_REWARD_DAYS more access.

The code is typed in the same box as promo codes (it is told apart by its FRIEND- prefix)."""

import secrets
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.config import REFERRAL_PERCENT_OFF, REFERRAL_REWARD_DAYS
from app.email import send_referral_reversed_email, send_referral_reward_email, send_safely
from app.models import Invoice, InvoiceStatus, Order, PromoCode, User, utcnow_naive
from app.promo import PromoError, normalise
from app.team import sync_members

PREFIX = "FRIEND-"
# no 0/O/1/I: codes get read out and retyped
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def is_referral_code(code: str) -> bool:
    return normalise(code).startswith(PREFIX)


def ensure_code(db: Session, user: User) -> str:
    """The user's code, made on first use. The caller commits."""
    if user.referral_code:
        return user.referral_code
    while True:
        code = PREFIX + "".join(secrets.choice(_ALPHABET) for _ in range(6))
        taken = db.query(User.id).filter(User.referral_code == code).first()
        clash = db.query(PromoCode.id).filter(PromoCode.code == code).first()
        if not taken and not clash:
            break
    user.referral_code = code
    return code


def has_paid_before(db: Session, user: User) -> bool:
    return (
        db.query(Invoice.id)
        .join(Order, Order.id == Invoice.order_id)
        .filter(Order.user_id == user.id, Invoice.status == InvoiceStatus.paid)
        .first()
        is not None
    )


def find_referrer(db: Session, code: str, user: User | None) -> User:
    """Who owns this code, if it may be used by `user` (None = not known yet: only the code is checked)."""
    referrer = db.query(User).filter(User.referral_code == normalise(code)).first()
    if referrer is None:  # same message as a promo code that never existed
        raise PromoError("That code isn't valid")
    if user is not None:
        if referrer.id == user.id:
            raise PromoError("You can't use your own invite code")
        if has_paid_before(db, user):
            raise PromoError("Invite codes are for a first plan only")
    return referrer


def reward_referrer(db: Session, invoice: Invoice) -> None:
    """Once the friend's invoice is paid, give the referrer their days: once per order. The caller commits."""
    order = invoice.order
    if not order or not order.referrer_id or order.referral_rewarded_at is not None:
        return
    referrer = db.get(User, order.referrer_id)
    if referrer is None:  # deleted since
        return
    order.referral_rewarded_at = utcnow_naive()
    base = referrer.end_date if referrer.end_date and referrer.end_date > date.today() else date.today()
    referrer.end_date = base + timedelta(days=REFERRAL_REWARD_DAYS)
    referrer.active = True
    sync_members(db, referrer)
    send_safely(send_referral_reward_email, referrer.email, REFERRAL_REWARD_DAYS, referrer.end_date.isoformat())


def reverse_reward(db: Session, invoice: Invoice) -> None:
    """The friend got all their money back: take the referrer's days back too, so a payment that is
    refunded straight away can't be used to farm free days. A partial or proportional refund keeps the
    reward (the friend did use the plan). The caller commits."""
    order = invoice.order
    if not order or not order.referrer_id or order.referral_rewarded_at is None:
        return
    referrer = db.get(User, order.referrer_id)
    order.referral_rewarded_at = None
    order.referrer_id = None  # one reward per order, and this one is gone for good
    if referrer is None:
        return
    if referrer.end_date:
        referrer.end_date = referrer.end_date - timedelta(days=REFERRAL_REWARD_DAYS)
        if referrer.end_date <= date.today():
            referrer.active = False
        sync_members(db, referrer)
    send_safely(send_referral_reversed_email, referrer.email, REFERRAL_REWARD_DAYS)


def stats(db: Session, user: User) -> dict:
    friends = db.query(Order).filter(Order.referrer_id == user.id, Order.referral_rewarded_at.is_not(None)).count()
    return {
        "code": user.referral_code,
        "percent_off": REFERRAL_PERCENT_OFF,
        "reward_days": REFERRAL_REWARD_DAYS,
        "friends_paid": friends,
        "days_earned": friends * REFERRAL_REWARD_DAYS,
    }
