from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import PRODUCT_PRICES, VAT_RATE
from app.database import get_db
from app.deps import get_current_user
from app.email import send_order_confirmation_email
from app.models import Invoice, InvoiceStatus, Order, User
from app.schemas import CreateOrderRequest, OrderOut, ProductOut

router = APIRouter()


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
    return OrderOut(
        id=order.id,
        product=order.product,
        price=float(order.price),
        order_date=order.order_date,
        invoice_status=invoice.status.value if invoice else None,
    )


@router.get("/products", response_model=list[ProductOut])
def list_products():
    return [ProductOut(product=p, price=price) for p, price in PRODUCT_PRICES.items()]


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

    today = date.today()
    order = Order(
        customer_name=user.email,
        email=user.email,
        product=payload.product,
        price=price,
        order_date=today,
        account_created=True,
        user_id=user.id,
    )
    db.add(order)
    db.flush()

    invoice = Invoice(
        invoice_number=_next_invoice_number(db, str(today.year)),
        order_id=order.id,
        invoice_date=today,
        amount=price,
        vat_amount=round(price * VAT_RATE, 2),
        status=InvoiceStatus.unpaid,
    )
    db.add(invoice)
    db.commit()
    db.refresh(order)

    send_order_confirmation_email(
        user.email, invoice.invoice_number, order.product, float(invoice.amount), float(invoice.vat_amount)
    )
    return _order_out(order)
