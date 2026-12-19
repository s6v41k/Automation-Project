"""Staff-side refunds: see a customer's invoices and give the money back for a paid one.

A refund is always for the whole invoice. If the customer paid by card the money goes back through
Stripe; a bank-transfer payment is refunded by a person (we don't move money from here), and
staff just record that it was done. Either way the plan the invoice gave is taken back.
Refunds made on Stripe's own dashboard come in through the webhook (routers/payments.py).
"""

import logging
from datetime import datetime
from typing import Literal

import stripe
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit
from app.billing import refund_invoice, refund_options
from app.config import STRIPE_SECRET_KEY
from app.credit_note_pdf import render_credit_note_pdf
from app.database import get_db
from app.deps import admin_actor
from app.email import send_refund_email, send_safely
from app.models import Invoice, InvoiceStatus, Order, User
from app.routers.payments import card_payments_enabled

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal")


class InvoiceRow(BaseModel):
    id: int
    invoice_number: str
    product: str | None
    invoice_date: str
    total: float
    status: str  # unpaid, paid, mismatched, cancelled, refunded
    paid_by: str | None  # "card" or "bank" for a paid invoice
    refunded_at: datetime | None
    refund_amount: float | None  # what went back, if refunded
    can_refund: bool
    refund_full: float | None  # what a full refund would be
    refund_proportional: float | None  # total minus the days already used (plans with a period only)
    used_days: int | None
    period_days: int | None


class RefundIn(BaseModel):
    mode: Literal["full", "proportional"] = "full"


class RefundOut(BaseModel):
    invoice_id: int
    amount: float
    method: str  # "card": Stripe sent the money back. "bank": staff must send it
    refunded_at: datetime
    note: str


def _row(invoice: Invoice) -> InvoiceRow:
    paid = invoice.status == InvoiceStatus.paid
    can = paid and invoice.refunded_at is None
    options = refund_options(invoice) if can else {}
    return InvoiceRow(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        product=invoice.order.product if invoice.order else None,
        invoice_date=str(invoice.invoice_date),
        total=round(float(invoice.amount) + float(invoice.vat_amount), 2),
        status="refunded" if invoice.refunded_at else invoice.status.value,
        paid_by=("card" if invoice.stripe_payment_intent else "bank") if paid else None,
        refunded_at=invoice.refunded_at,
        refund_amount=(
            float(invoice.refund_amount)
            if invoice.refund_amount is not None
            else round(float(invoice.amount) + float(invoice.vat_amount), 2)
        )
        if invoice.refunded_at
        else None,
        can_refund=can,
        refund_full=options["full"] if can else None,
        refund_proportional=options["proportional"] if can else None,
        used_days=options["used_days"] if can else None,
        period_days=options["period_days"] if can else None,
    )


def _credit_note(invoice: Invoice) -> bytes | None:
    try:
        return render_credit_note_pdf(invoice.order, invoice)
    except Exception:  # the refund stands; the email just won't carry the PDF
        logger.exception("Could not render the credit note for %s", invoice.invoice_number)
        return None


@router.get("/users/{user_id}/invoices", response_model=list[InvoiceRow])
def customer_invoices(user_id: int, db: Session = Depends(get_db)):
    if not db.get(User, user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    invoices = (
        db.query(Invoice)
        .join(Order, Order.id == Invoice.order_id)
        .filter(Order.user_id == user_id)
        .order_by(Invoice.id.desc())
        .all()
    )
    return [_row(i) for i in invoices]


@router.post("/invoices/{invoice_id}/refund", response_model=RefundOut)
def refund(
    invoice_id: int,
    payload: RefundIn | None = None,
    db: Session = Depends(get_db),
    actor: str = Depends(admin_actor),
):
    mode = payload.mode if payload else "full"
    # locked, so two staff clicking at once can't refund the same invoice twice
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).with_for_update().first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if invoice.refunded_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This invoice was already refunded")
    if invoice.status != InvoiceStatus.paid:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only a paid invoice can be refunded")

    options = refund_options(invoice)
    amount = options["full"]
    if mode == "proportional":
        if options["proportional"] is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="There is nothing proportional to refund for this order: refund it in full or not at all",
            )
        amount = options["proportional"]

    by_card = bool(invoice.stripe_payment_intent)
    ref = "manual"
    if by_card:
        if not card_payments_enabled():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="This was a card payment but Stripe isn't set up here: refund it on Stripe's dashboard",
            )
        try:
            result = stripe.StripeClient(STRIPE_SECRET_KEY).v1.refunds.create(
                params={
                    "payment_intent": invoice.stripe_payment_intent,
                    "amount": round(amount * 100),
                    "reason": "requested_by_customer",
                }
            )
        except stripe.StripeError as exc:
            logger.exception("Stripe refused the refund of invoice %s", invoice.invoice_number)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY, detail="Stripe didn't accept the refund. Nothing was changed."
            ) from exc
        ref = result.id

    note = refund_invoice(db, invoice, ref, amount)
    audit.record(
        db, actor, "invoice.refund", f"invoice:{invoice.id}", f"{invoice.invoice_number}, {mode} EUR {amount:.2f}, {'card' if by_card else 'bank'}; {note}"
    )
    db.commit()

    to = invoice.order.email if invoice.order else None
    if to:
        send_safely(send_refund_email, to, invoice.invoice_number, amount, by_card, _credit_note(invoice))
    return RefundOut(
        invoice_id=invoice.id,
        amount=amount,
        method="card" if by_card else "bank",
        refunded_at=invoice.refunded_at,
        note="The money is on its way back to the card."
        if by_card
        else "Send the money back by bank transfer yourself: nothing has been moved from here.",
    )
