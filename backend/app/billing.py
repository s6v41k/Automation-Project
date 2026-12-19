"""What happens to an account once an invoice is paid. Shared by every way of
paying: a bank payment matched by n8n (routers/internal.py) and a card payment
confirmed by Stripe (routers/payments.py)."""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.config import PRODUCT_RENEWAL_DAYS
from app.models import Invoice, InvoiceStatus, User, utcnow_naive
from app.referral import reverse_reward, reward_referrer
from app.team import sync_members


def settle_invoice(db: Session, invoice: Invoice) -> None:
    """Mark the invoice paid and start (or extend) the customer's plan. The caller commits."""
    invoice.status = InvoiceStatus.paid
    activate_user_from_paid_invoice(db, invoice)
    reward_referrer(db, invoice)


def activate_user_from_paid_invoice(db: Session, invoice: Invoice) -> None:
    """A paid invoice from a live checkout order activates/extends the
    matching User. Historical orders (imported from the original Excel
    export) have no user_id and are left alone, same as before this existed.
    """
    if not invoice.order or not invoice.order.user_id:
        return
    user = db.query(User).filter(User.id == invoice.order.user_id).first()
    if not user:
        return
    user.active = True
    renewal_days = PRODUCT_RENEWAL_DAYS.get(invoice.order.product)
    if renewal_days:
        base = user.end_date if user.end_date and user.end_date > date.today() else date.today()
        user.end_date = base + timedelta(days=renewal_days)
    if invoice.order.product == "team":
        user.product = "team"
    sync_members(db, user)


def invoice_total(invoice: Invoice) -> float:
    return round(float(invoice.amount) + float(invoice.vat_amount), 2)


def refund_options(invoice: Invoice) -> dict:
    """What a refund of this paid invoice could be: the whole total, or (for a plan with a period)
    the total minus the share of the period already used, counting from the order date, today included.
    `proportional` is None when there is nothing proportional to give (no period, or fully used)."""
    total = invoice_total(invoice)
    period = PRODUCT_RENEWAL_DAYS.get(invoice.order.product) if invoice.order else None
    used = None
    proportional = None
    if period and invoice.order:
        used = min(period, max(0, (date.today() - invoice.order.order_date).days + 1))
        amount = round(total * (period - used) / period, 2)
        proportional = amount if amount > 0 else None
    return {"full": total, "proportional": proportional, "used_days": used, "period_days": period}


def refund_invoice(db: Session, invoice: Invoice, ref: str, amount: float | None = None) -> str:
    """Record that a paid invoice was refunded in full and take back what it gave: the days its
    plan added to the customer's end date (a longer plan bought separately keeps its own time).
    If that leaves them with no time, the account is switched off. Colleagues on a team licence
    keep their own end dates. The caller commits. Returns a short note for the audit log."""
    invoice.refunded_at = utcnow_naive()
    invoice.refund_ref = ref
    invoice.refund_amount = invoice_total(invoice) if amount is None else amount
    if invoice.refund_amount >= invoice_total(invoice):
        reverse_reward(db, invoice)
    if not invoice.order or not invoice.order.user_id:
        return "no account to change"
    user = db.get(User, invoice.order.user_id)
    if not user:
        return "no account to change"
    days = PRODUCT_RENEWAL_DAYS.get(invoice.order.product, 0)
    if days and user.end_date:
        user.end_date = user.end_date - timedelta(days=days)
    if user.end_date is None or user.end_date <= date.today():  # nothing left beyond today
        user.active = False
    return f"plan -{days} days, account {'on until ' + str(user.end_date) if user.active else 'off'}"
