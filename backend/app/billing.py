"""What happens to an account once an invoice is paid. Shared by every way of
paying: a bank payment matched by n8n (routers/internal.py) and a card payment
confirmed by Stripe (routers/payments.py)."""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.config import PRODUCT_RENEWAL_DAYS
from app.models import Invoice, InvoiceStatus, User
from app.team import sync_members


def settle_invoice(db: Session, invoice: Invoice) -> None:
    """Mark the invoice paid and start (or extend) the customer's plan. The caller commits."""
    invoice.status = InvoiceStatus.paid
    activate_user_from_paid_invoice(db, invoice)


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
