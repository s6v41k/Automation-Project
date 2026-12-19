"""Paying an invoice by card, through Stripe Checkout.

The customer is sent to Stripe's hosted page (so card details never touch our
servers), and Stripe tells us the result with a signed webhook. The webhook is
the only thing that marks an invoice paid: coming back to the site proves
nothing. Without the Stripe keys the whole thing is switched off and customers
pay by bank transfer as before.
"""

import logging

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import audit
from app.billing import refund_invoice, settle_invoice
from app.config import FRONTEND_URL, PAYMENT_CURRENCY, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET
from app.credit_note_pdf import render_credit_note_pdf
from app.database import get_db
from app.deps import get_current_user
from app.email import send_refund_email, send_safely
from app.metrics import payments_matched_total
from app.models import Invoice, InvoiceStatus, Order, User

logger = logging.getLogger(__name__)
router = APIRouter()

# Stripe sends these when a card payment has gone through (the second one covers
# payment methods that confirm a little later).
PAID_EVENTS = {"checkout.session.completed", "checkout.session.async_payment_succeeded"}


class CheckoutOut(BaseModel):
    url: str


def card_payments_enabled() -> bool:
    return bool(STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET)


def _cents(invoice: Invoice) -> int:
    return round((float(invoice.amount) + float(invoice.vat_amount)) * 100)


def _create_session(invoice: Invoice, order: Order) -> stripe.checkout.Session:
    client = stripe.StripeClient(STRIPE_SECRET_KEY)
    return client.v1.checkout.sessions.create(
        params={
            "mode": "payment",
            "client_reference_id": str(invoice.id),
            "customer_email": order.email,
            "line_items": [
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": PAYMENT_CURRENCY,
                        "unit_amount": _cents(invoice),
                        "product_data": {
                            "name": f"LoopCasts {order.product} plan",
                            "description": f"Invoice {invoice.invoice_number}, VAT included",
                        },
                    },
                }
            ],
            "success_url": f"{FRONTEND_URL}/account?payment=success",
            "cancel_url": f"{FRONTEND_URL}/account?payment=cancelled",
        }
    )


@router.post("/orders/{order_id}/checkout", response_model=CheckoutOut)
def start_checkout(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not card_payments_enabled():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Card payments aren't available")
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    invoice = order.invoices[0] if order and order.invoices else None
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if invoice.status != InvoiceStatus.unpaid:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only an unpaid order can be paid")

    try:
        session = _create_session(invoice, order)
    except stripe.StripeError as exc:
        logger.exception("Stripe refused checkout for invoice %s", invoice.invoice_number)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The card payment page isn't available right now. Please try again, or pay by bank transfer.",
        ) from exc
    invoice.stripe_session_id = session.id
    db.commit()
    return CheckoutOut(url=session.url)


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    if not card_payments_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    body = await request.body()
    try:
        event = stripe.Webhook.construct_event(
            body, request.headers.get("stripe-signature", ""), STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid signature") from exc

    event = event.to_dict()  # the library's own object isn't a dict (no .get)
    if event["type"] in PAID_EVENTS:
        _handle_paid_session(db, event["data"]["object"])
    elif event["type"] == "charge.refunded":
        _handle_refunded_charge(db, event["data"]["object"])
    # Anything else is an event we didn't ask for or don't act on: acknowledge it,
    # or Stripe keeps retrying.
    return {"received": True}


def _handle_paid_session(db: Session, session) -> None:
    if session.get("payment_status") != "paid":
        return  # e.g. a delayed method that hasn't confirmed yet
    ref = session.get("client_reference_id") or ""
    # Locked, so two deliveries of the same event at once can't both extend the plan.
    invoice = db.query(Invoice).filter(Invoice.id == int(ref)).with_for_update().first() if ref.isdigit() else None
    if invoice is None:
        # Not ours (or deleted). Nothing to do, and a retry won't change that.
        logger.error("Stripe payment %s refers to an unknown invoice %r", session.get("id"), ref)
        return
    if invoice.status == InvoiceStatus.paid:
        return  # Stripe delivers events at least once, so repeats are normal
    if invoice.status == InvoiceStatus.cancelled:
        # The customer cancelled while on Stripe's page. The money has arrived, so
        # this needs a person (a refund): don't activate anything.
        logger.error("Card payment %s arrived for cancelled invoice %s: refund needed", session.get("id"), invoice.invoice_number)
        return
    if session.get("amount_total") != _cents(invoice) or session.get("currency") != PAYMENT_CURRENCY:
        logger.error("Card payment %s does not match invoice %s: put under review", session.get("id"), invoice.invoice_number)
        invoice.status = InvoiceStatus.mismatched
        invoice.stripe_session_id = session.get("id")
        db.commit()
        return

    invoice.stripe_session_id = session.get("id")
    invoice.stripe_payment_intent = session.get("payment_intent")
    settle_invoice(db, invoice)
    db.commit()
    payments_matched_total.labels(source="stripe").inc()


def _handle_refunded_charge(db: Session, charge) -> None:
    """A refund made on Stripe's side (their dashboard) must take the plan back too. Refunds
    that staff start from our dashboard are already recorded, so this finds nothing to do."""
    intent = charge.get("payment_intent")
    if not intent or not charge.get("refunded"):  # not a full refund: a person has to decide
        if intent:
            logger.warning("Partial refund on payment %s: nothing changed, please review", intent)
        return
    invoice = db.query(Invoice).filter(Invoice.stripe_payment_intent == intent).with_for_update().first()
    if invoice is None or invoice.refunded_at is not None:
        return
    note = refund_invoice(db, invoice, "stripe-dashboard")
    audit.record(db, "stripe", "invoice.refund", f"invoice:{invoice.id}", f"{invoice.invoice_number}, made on Stripe; {note}")
    db.commit()
    _tell_customer(invoice, by_card=True)


def _tell_customer(invoice: Invoice, by_card: bool) -> None:
    to = invoice.order.email if invoice.order else None
    if to:
        total = float(invoice.amount) + float(invoice.vat_amount)
        try:
            note = render_credit_note_pdf(invoice.order, invoice)
        except Exception:
            logger.exception("Could not render the credit note for %s", invoice.invoice_number)
            note = None
        send_safely(send_refund_email, to, invoice.invoice_number, total, by_card, note)
