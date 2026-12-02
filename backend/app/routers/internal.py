from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import GRACE_PERIOD_DAYS
from app.database import get_db
from app.metrics import (
    accounts_deactivated_total,
    accounts_expiring_gauge,
    accounts_lapsed_gauge,
    accounts_reactivated_total,
    payments_matched_total,
    payments_unmatched_gauge,
)
from app.models import BankTransaction, Invoice, InvoiceStatus, User
from app.schemas import AccountOut, InvoiceCandidateOut, MatchPaymentRequest, PaymentOut
from app.security import require_internal_key

router = APIRouter(prefix="/internal", dependencies=[Depends(require_internal_key)])

# Candidate matching windows for the plain-SQL pre-filter the n8n AI step
# picks from (see Phase 4) — generous enough to catch late/early payers.
CANDIDATE_DATE_WINDOW_DAYS = 14
CANDIDATE_AMOUNT_TOLERANCE = 5


@router.get("/accounts/expiring", response_model=list[AccountOut])
def accounts_expiring(within_days: int = 30, db: Session = Depends(get_db)):
    today = date.today()
    cutoff = today + timedelta(days=within_days)
    result = (
        db.query(User)
        .filter(User.active.is_(True), User.end_date.isnot(None), User.end_date.between(today, cutoff))
        .all()
    )
    accounts_expiring_gauge.set(len(result))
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
def deactivate_account(account_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == account_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    user.active = False
    db.commit()
    db.refresh(user)
    accounts_deactivated_total.inc()
    return user


@router.post("/accounts/{account_id}/reactivate", response_model=AccountOut)
def reactivate_account(account_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == account_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    user.active = True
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
            Invoice.status != InvoiceStatus.paid,
            Invoice.invoice_date.between(window_start, window_end),
            Invoice.amount.between(
                txn.amount - CANDIDATE_AMOUNT_TOLERANCE, txn.amount + CANDIDATE_AMOUNT_TOLERANCE
            ),
        )
        .order_by(Invoice.invoice_date)
        .all()
    )


@router.post("/payments/{payment_id}/match")
def match_payment(payment_id: int, payload: MatchPaymentRequest, db: Session = Depends(get_db)):
    txn = db.query(BankTransaction).filter(BankTransaction.id == payment_id).first()
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    invoice = db.query(Invoice).filter(Invoice.id == payload.invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    txn.matched_invoice_id = invoice.id
    if invoice.status != InvoiceStatus.mismatched:
        invoice.status = InvoiceStatus.paid
    db.commit()
    payments_matched_total.labels(source=payload.source).inc()
    return {"status": "matched", "transaction_id": txn.id, "invoice_id": invoice.id}
