from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import audit
from app.billing import settle_invoice
from app.config import FRONTEND_URL, GRACE_PERIOD_DAYS
from app.database import get_db
from app.deps import admin_actor, staff_actor
from app.metrics import (
    accounts_deactivated_total,
    accounts_expiring_gauge,
    accounts_lapsed_gauge,
    accounts_reactivated_total,
    payments_matched_total,
    payments_unmatched_gauge,
)
from app.models import BankTransaction, Invoice, InvoiceStatus, User
from app.schemas import (
    AccountOut,
    ExpiringAccountOut,
    InvoiceCandidateOut,
    MatchPaymentRequest,
    PaymentOut,
)
from app.security import create_unsubscribe_token

router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])

# Candidate matching windows for the plain-SQL pre-filter the n8n AI step
# picks from (see Phase 4) — generous enough to catch late/early payers.
CANDIDATE_DATE_WINDOW_DAYS = 14
CANDIDATE_AMOUNT_TOLERANCE = 5


@router.get(
    "/accounts/expiring", response_model=list[ExpiringAccountOut], response_model_exclude_none=True
)
def accounts_expiring(
    within_days: int = 30, include_unsubscribe_url: bool = False, db: Session = Depends(get_db)
):
    today = date.today()
    cutoff = today + timedelta(days=within_days)
    users = (
        db.query(User)
        .filter(
            User.active.is_(True),
            User.email_reminders.is_(True),  # opted-out accounts aren't reminded
            User.end_date.isnot(None),
            User.end_date.between(today, cutoff),
        )
        .all()
    )
    accounts_expiring_gauge.set(len(users))

    result = []
    for user in users:
        item = ExpiringAccountOut.model_validate(user)
        if include_unsubscribe_url:
            item.unsubscribe_url = f"{FRONTEND_URL}/unsubscribe?token={create_unsubscribe_token(user.id)}"
        result.append(item)
    return result


@router.get("/accounts/lapsed", response_model=list[AccountOut])
def accounts_lapsed(db: Session = Depends(get_db)):
    cutoff = date.today() - timedelta(days=GRACE_PERIOD_DAYS)
    result = (
        db.query(User)
        .filter(User.active.is_(True), User.end_date.isnot(None), User.end_date < cutoff)
        .all()
    )
    accounts_lapsed_gauge.set(len(result))
    return result


@router.post("/accounts/{account_id}/deactivate", response_model=AccountOut)
def deactivate_account(account_id: int, db: Session = Depends(get_db), actor: str = Depends(staff_actor)):
    user = db.query(User).filter(User.id == account_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    user.active = False
    audit.record(db, actor, "user.deactivate", f"user:{user.id}")
    db.commit()
    db.refresh(user)
    accounts_deactivated_total.inc()
    return user


@router.post("/accounts/{account_id}/reactivate", response_model=AccountOut)
def reactivate_account(account_id: int, db: Session = Depends(get_db), actor: str = Depends(staff_actor)):
    user = db.query(User).filter(User.id == account_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    user.active = True
    audit.record(db, actor, "user.reactivate", f"user:{user.id}")
    db.commit()
    db.refresh(user)
    accounts_reactivated_total.inc()
    return user


@router.get("/payments/unmatched", response_model=list[PaymentOut])
def payments_unmatched(db: Session = Depends(get_db)):
    result = db.query(BankTransaction).filter(BankTransaction.matched_invoice_id.is_(None)).all()
    payments_unmatched_gauge.set(len(result))
    return result


@router.get("/payments/{payment_id}/candidates", response_model=list[InvoiceCandidateOut])
def payment_candidates(payment_id: int, db: Session = Depends(get_db)):
    txn = db.query(BankTransaction).filter(BankTransaction.id == payment_id).first()
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    window_start = txn.date - timedelta(days=CANDIDATE_DATE_WINDOW_DAYS)
    window_end = txn.date + timedelta(days=CANDIDATE_DATE_WINDOW_DAYS)

    return (
        db.query(Invoice)
        .filter(
            # Open invoices only: not already paid, and not one the customer
            # cancelled (a payment for those has to be handled by a human).
            Invoice.status.in_([InvoiceStatus.unpaid, InvoiceStatus.mismatched]),
            Invoice.invoice_date.between(window_start, window_end),
            Invoice.amount.between(
                txn.amount - CANDIDATE_AMOUNT_TOLERANCE, txn.amount + CANDIDATE_AMOUNT_TOLERANCE
            ),
        )
        .order_by(Invoice.invoice_date)
        .all()
    )


@router.post("/payments/{payment_id}/match")
def match_payment(
    payment_id: int, payload: MatchPaymentRequest, db: Session = Depends(get_db), actor: str = Depends(admin_actor)
):
    txn = db.query(BankTransaction).filter(BankTransaction.id == payment_id).first()
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    invoice = db.query(Invoice).filter(Invoice.id == payload.invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if invoice.status == InvoiceStatus.cancelled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invoice was cancelled by the customer — handle this payment manually (refund?)",
        )

    txn.matched_invoice_id = invoice.id
    if invoice.status != InvoiceStatus.mismatched:
        settle_invoice(db, invoice)
    audit.record(db, actor, "payment.match", f"payment:{txn.id}", f"invoice {invoice.invoice_number}, via {payload.source}")
    db.commit()
    payments_matched_total.labels(source=payload.source).inc()
    return {"status": "matched", "transaction_id": txn.id, "invoice_id": invoice.id}
