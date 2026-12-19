"""Accounting export: one month of invoices and credit notes as a CSV an accountant can open in Excel.

Admin only (it holds every customer's name and VAT number). Each download is written to the audit log.
"""

import csv
import io
import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app import audit
from app.credit_note_pdf import credit_amounts, credit_note_number
from app.database import get_db
from app.deps import admin_actor, staff_actor
from app.models import Invoice, Order

router = APIRouter(prefix="/internal", dependencies=[Depends(staff_actor)])

COLUMNS = [
    "document",
    "number",
    "date",
    "refers_to",
    "customer",
    "company",
    "vat_number",
    "country",
    "email",
    "product",
    "promo_code",
    "net",
    "vat",
    "total",
    "status",
    "paid_by",
]
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _safe(value) -> str:
    """Text a spreadsheet would run as a formula (a customer typed "=HYPERLINK(...)" as their name)
    gets a leading apostrophe so it stays text. Numbers are written by _money and never pass here."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_START) else text


def _money(value: float) -> str:
    return f"{value:.2f}"


def _month_bounds(month: str) -> tuple[date, date]:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(status_code=422, detail="month looks like 2026-12")
    year, number = int(month[:4]), int(month[5:])
    start = date(year, number, 1)
    end = date(year + (number == 12), number % 12 + 1, 1)
    return start, end


def _party(order: Order | None) -> list[str]:
    if not order:
        return ["", "", "", "", ""]
    return [order.customer_name, order.company or "", order.vat_number or "", order.country or "", order.email]


@router.get("/exports/invoices.csv")
def export_invoices(
    month: str = Query(description="YYYY-MM"), db: Session = Depends(get_db), actor: str = Depends(admin_actor)
):
    start, end = _month_bounds(month)
    invoices = (
        db.query(Invoice).filter(Invoice.invoice_date >= start, Invoice.invoice_date < end).order_by(Invoice.invoice_number).all()
    )
    credited = (
        db.query(Invoice)
        .filter(
            Invoice.refunded_at.isnot(None),
            Invoice.refunded_at >= datetime.combine(start, datetime.min.time()),
            Invoice.refunded_at < datetime.combine(end, datetime.min.time()),
        )
        .order_by(Invoice.refunded_at)
        .all()
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for invoice in invoices:
        order = invoice.order
        net, vat = float(invoice.amount), float(invoice.vat_amount)
        paid_by = ""
        if invoice.status.value == "paid":
            paid_by = "card" if invoice.stripe_payment_intent else "bank"
        writer.writerow(
            [
                "invoice",
                _safe(invoice.invoice_number),
                invoice.invoice_date.isoformat(),
                "",
                *map(_safe, _party(order)),
                _safe(order.product if order else ""),
                _safe(order.promo_code if order else ""),
                _money(net),
                _money(vat),
                _money(net + vat),
                "refunded" if invoice.refunded_at else invoice.status.value,
                paid_by,
            ]
        )
    for invoice in credited:
        order = invoice.order
        net, vat, total = credit_amounts(invoice)
        writer.writerow(
            [
                "credit_note",
                _safe(credit_note_number(invoice)),
                invoice.refunded_at.date().isoformat(),
                _safe(invoice.invoice_number),
                *map(_safe, _party(order)),
                _safe(order.product if order else ""),
                _safe(order.promo_code if order else ""),
                _money(-net),
                _money(-vat),
                _money(-total),
                "credited",
                "card" if invoice.stripe_payment_intent else "bank",
            ]
        )
    audit.record(db, actor, "export.invoices", f"month:{month}", f"{len(invoices)} invoices, {len(credited)} credit notes")
    db.commit()
    # a BOM, so Excel opens accented names as UTF-8
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="loopcasts-invoices-{month}.csv"', "Cache-Control": "no-store"},
    )
