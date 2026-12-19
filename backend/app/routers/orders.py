import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import referral
from app.config import (
    PAYMENT_BENEFICIARY,
    PAYMENT_IBAN,
    PRODUCT_PRICES,
    PRODUCT_RENEWAL_DAYS,
    REFERRAL_PERCENT_OFF,
    TEAM_SEATS,
    VAT_RATE,
)
from app.credit_note_pdf import credit_note_number, render_credit_note_pdf
from app.database import get_db
from app.deps import _user_from_token, get_current_user, optional_bearer_scheme
from app.email import send_order_confirmation_email, send_safely
from app.invoice_pdf import render_invoice_pdf
from app.models import Invoice, InvoiceStatus, Order, User, utcnow_naive
from app.promo import (
    PromoError,
    discounted,
    find_usable,
    give_back_one_use,
    normalise,
    take_one_use,
)
from app.rate_limit import check_rate_limit
from app.routers.payments import card_payments_enabled
from app.schemas import CreateOrderRequest, OrderOut, ProductOut, PromoCheckOut, PromoCheckRequest

logger = logging.getLogger(__name__)
router = APIRouter()

RATE_LIMIT_PROMO_CHECK = (30, 10 * 60)  # 30 checks / 10 min, keyed by client IP


class PaymentInfoOut(BaseModel):
    beneficiary: str | None
    iban: str | None
    card_enabled: bool


def _next_invoice_number(db: Session, year: str) -> str:
    prefix = f"{year}-"
    latest = (
        db.query(Invoice.invoice_number)
        .filter(Invoice.invoice_number.like(f"{prefix}%"))
        .order_by(Invoice.invoice_number.desc())
        .first()
    )
    next_n = int(latest[0].split("-")[1]) + 1 if latest else 1
    return f"{prefix}{next_n:04d}"


def _order_out(order: Order) -> OrderOut:
    invoice = order.invoices[0] if order.invoices else None
    vat = float(invoice.vat_amount) if invoice else None
    return OrderOut(
        id=order.id,
        product=order.product,
        price=float(order.price),
        vat_amount=vat,
        total=round(float(order.price) + vat, 2) if vat is not None else None,
        order_date=order.order_date,
        invoice_number=invoice.invoice_number if invoice else None,
        invoice_status=("refunded" if invoice.refunded_at else invoice.status.value) if invoice else None,
        promo_code=order.promo_code,
        discount_amount=float(order.discount_amount) if order.discount_amount is not None else None,
    )


@router.get("/products", response_model=list[ProductOut])
def list_products():
    # VAT is shown up front: the price a customer sees here is broken down
    # into net + VAT = total, the same numbers that end up on the invoice.
    out = []
    for product, price in PRODUCT_PRICES.items():
        vat = round(price * VAT_RATE, 2)
        out.append(
            ProductOut(
                product=product,
                price=price,
                vat_amount=vat,
                total=round(price + vat, 2),
                duration_days=PRODUCT_RENEWAL_DAYS.get(product),
                seats=TEAM_SEATS if product == "team" else None,
            )
        )
    return out


@router.post("/promo/check", response_model=PromoCheckOut)
def check_promo(
    payload: PromoCheckRequest,
    request: Request,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer_scheme),
):
    """What a code would do to a plan's price, before anything is ordered. Rate limited:
    otherwise it is a free way to guess codes."""
    check_rate_limit(f"promo:{request.client.host if request.client else 'unknown'}", *RATE_LIMIT_PROMO_CHECK)
    price = PRODUCT_PRICES.get(payload.product)
    if price is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown product")
    try:
        if referral.is_referral_code(payload.code):
            # A logged-in customer also learns up front if the code is their own or they've paid before.
            user = _user_from_token(credentials.credentials, db) if credentials else None
            referral.find_referrer(db, payload.code, user)
            code, percent_off = normalise(payload.code), REFERRAL_PERCENT_OFF
        else:
            promo = find_usable(db, payload.code)
            code, percent_off = promo.code, promo.percent_off
    except PromoError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    net, vat, total, discount = discounted(price, percent_off)
    return PromoCheckOut(code=code, percent_off=percent_off, discount=discount, price=net, vat_amount=vat, total=total)


@router.get("/payment-info", response_model=PaymentInfoOut)
def payment_info():
    return PaymentInfoOut(
        beneficiary=PAYMENT_BENEFICIARY or None, iban=PAYMENT_IBAN or None, card_enabled=card_payments_enabled()
    )


@router.get("/orders/me", response_model=list[OrderOut])
def my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.order_date.desc(), Order.id.desc())
        .all()
    )
    return [_order_out(o) for o in orders]


@router.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: CreateOrderRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    price = PRODUCT_PRICES.get(payload.product)
    if price is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown product")

    discount = None
    vat = round(price * VAT_RATE, 2)
    promo = None
    code = None
    referrer_id = None
    if payload.promo_code and payload.promo_code.strip():
        try:
            if referral.is_referral_code(payload.promo_code):
                referrer_id = referral.find_referrer(db, payload.promo_code, user).id
                code, percent_off = normalise(payload.promo_code), REFERRAL_PERCENT_OFF
            else:
                promo = find_usable(db, payload.promo_code)
                take_one_use(db, promo)
                code, percent_off = promo.code, promo.percent_off
        except PromoError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        price, vat, _, discount = discounted(price, percent_off)

    today = date.today()
    order = Order(
        customer_name=user.email,
        email=user.email,
        product=payload.product,
        price=price,
        order_date=today,
        account_created=True,
        user_id=user.id,
        consent_at=utcnow_naive(),
        promo_code=code,
        discount_amount=discount,
        referrer_id=referrer_id,
    )
    db.add(order)
    db.flush()

    invoice = Invoice(
        invoice_number=_next_invoice_number(db, str(today.year)),
        order_id=order.id,
        invoice_date=today,
        amount=price,
        vat_amount=vat,
        status=InvoiceStatus.unpaid,
    )
    db.add(invoice)
    db.commit()
    db.refresh(order)

    try:
        pdf = render_invoice_pdf(order, invoice)
    except Exception:  # the order is placed either way; the email just goes without the PDF
        logger.exception("Could not render invoice %s", invoice.invoice_number)
        pdf = None
    send_safely(
        send_order_confirmation_email,
        user.email,
        invoice.invoice_number,
        order.product,
        float(invoice.amount),
        float(invoice.vat_amount),
        pdf,
    )
    return _order_out(order)


@router.get("/orders/{order_id}/invoice.pdf")
def download_invoice(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    invoice = order.invoices[0] if order and order.invoices else None
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    if invoice.status == InvoiceStatus.cancelled:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This order was cancelled, so it has no invoice.")
    return Response(
        content=render_invoice_pdf(order, invoice),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="invoice-{invoice.invoice_number}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/orders/{order_id}/credit-note.pdf")
def download_credit_note(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    invoice = order.invoices[0] if order and order.invoices else None
    if not invoice or invoice.refunded_at is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No credit note for this order")
    return Response(
        content=render_credit_note_pdf(order, invoice),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="credit-note-{credit_note_number(invoice)}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    invoice = order.invoices[0] if order.invoices else None
    if not invoice or invoice.status != InvoiceStatus.unpaid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only unpaid orders can be cancelled here. For a refund on a paid order, contact us.",
        )
    invoice.status = InvoiceStatus.cancelled
    if order.promo_code and not order.referrer_id:  # invite codes have no use count
        give_back_one_use(db, order.promo_code)
    db.commit()
    db.refresh(order)
    return _order_out(order)
