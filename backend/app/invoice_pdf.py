"""The invoice as a PDF: what the customer pays, what VAT is in it, and how to pay.

One function, no state: it prints exactly what is in the database row, so the PDF
and the order screen can't disagree. Seller details come from the config and
lines that aren't configured are left off rather than invented.
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.config import (
    COMPANY_ADDRESS,
    COMPANY_NAME,
    COMPANY_REG_NUMBER,
    COMPANY_VAT_NUMBER,
    PAYMENT_BENEFICIARY,
    PAYMENT_IBAN,
    PRODUCT_RENEWAL_DAYS,
    SUPPORT_EMAIL,
)
from app.models import Invoice, InvoiceStatus, Order

INK = colors.HexColor("#0b1b33")
MUTED = colors.HexColor("#5b6b82")
RULE = colors.HexColor("#c9d4e3")
ACCENT = colors.HexColor("#0a86a8")
PAID_GREEN = colors.HexColor("#1b8a5a")
DUE_AMBER = colors.HexColor("#b36b00")

LEFT = 20 * mm
RIGHT = A4[0] - 20 * mm


def _text(value: str | None) -> str:
    """The built-in PDF fonts cover Western European text; anything else becomes '?'
    instead of an exception (or a blank box) in someone's invoice."""
    return (value or "").encode("cp1252", "replace").decode("cp1252")


def _money(amount: float) -> str:
    return f"\u20ac {amount:,.2f}"


def _period(product: str) -> str:
    days = PRODUCT_RENEWAL_DAYS.get(product)
    return f"{days} days of access from payment" if days else "One-off purchase"


def render_invoice_pdf(order: Order, invoice: Invoice) -> bytes:
    buffer = BytesIO()
    # uncompressed: the file is one small page, and tests (and grep) can read its text
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=0)
    pdf.setTitle(_text(f"Invoice {invoice.invoice_number}"))
    pdf.setAuthor(_text(COMPANY_NAME))
    _width, height = A4

    # --- header: seller on the left, invoice facts on the right ---------------
    y = height - 24 * mm
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(LEFT, y, "LoopCasts")
    pdf.setFillColor(ACCENT)
    pdf.rect(LEFT, y - 4 * mm, 14 * mm, 0.9 * mm, stroke=0, fill=1)

    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 9)
    seller = [COMPANY_NAME, *COMPANY_ADDRESS]
    if COMPANY_VAT_NUMBER:
        seller.append(f"VAT {COMPANY_VAT_NUMBER}")
    if COMPANY_REG_NUMBER:
        seller.append(f"Company no. {COMPANY_REG_NUMBER}")
    seller.append(SUPPORT_EMAIL)
    line_y = y - 11 * mm
    for line in seller:
        pdf.drawString(LEFT, line_y, _text(line))
        line_y -= 4.4 * mm

    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 26)
    pdf.drawRightString(RIGHT, y, "INVOICE")
    facts = [
        ("Invoice number", invoice.invoice_number),
        ("Invoice date", invoice.invoice_date.strftime("%d %B %Y")),
    ]
    fact_y = y - 11 * mm
    for label, value in facts:
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(MUTED)
        pdf.drawRightString(RIGHT - 38 * mm, fact_y, label)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.setFillColor(INK)
        pdf.drawRightString(RIGHT, fact_y, _text(value))
        fact_y -= 5.5 * mm

    # status tag
    paid = invoice.status == InvoiceStatus.paid
    tag, tag_color = ("PAID", PAID_GREEN) if paid else ("PAYMENT DUE", DUE_AMBER)
    pdf.setStrokeColor(tag_color)
    pdf.setFillColor(tag_color)
    pdf.setLineWidth(1.2)
    pdf.setFont("Helvetica-Bold", 10)
    tag_w = pdf.stringWidth(tag, "Helvetica-Bold", 10) + 8 * mm
    pdf.roundRect(RIGHT - tag_w, fact_y - 3 * mm, tag_w, 7 * mm, 1.5 * mm, stroke=1, fill=0)
    pdf.drawCentredString(RIGHT - tag_w / 2, fact_y - 0.6 * mm, tag)

    # --- billed to -------------------------------------------------------------
    y = min(line_y, fact_y) - 14 * mm
    pdf.setFillColor(ACCENT)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(LEFT, y, "BILLED TO")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica", 10)
    billed = [order.company or order.customer_name, order.email]
    if order.company and order.customer_name != order.email:
        billed.insert(1, order.customer_name)
    if order.vat_number:
        billed.append(f"VAT {order.vat_number}")
    if order.country:
        billed.append(order.country)
    for line in billed:
        y -= 5 * mm
        pdf.drawString(LEFT, y, _text(line))

    # --- the line item ---------------------------------------------------------
    y -= 14 * mm
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(LEFT, y, "DESCRIPTION")
    pdf.drawRightString(RIGHT, y, "AMOUNT (EXCL. VAT)")
    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(0.6)
    pdf.line(LEFT, y - 2.5 * mm, RIGHT, y - 2.5 * mm)

    net = float(invoice.amount)
    vat = float(invoice.vat_amount)
    total = round(net + vat, 2)
    rate = round(vat / net * 100) if net else 0
    # With a promo code the plan line shows the list price and the discount comes off below it.
    discount = float(order.discount_amount) if order.promo_code and order.discount_amount else 0.0

    y -= 9 * mm
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(LEFT, y, _text(f"LoopCasts {order.product.capitalize()} plan"))
    pdf.drawRightString(RIGHT, y, _money(round(net + discount, 2)))
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(MUTED)
    pdf.drawString(LEFT, y - 4.8 * mm, _text(f"Access to all courses \u00b7 {_period(order.product)}"))
    pdf.drawString(LEFT, y - 9 * mm, "The plan does not renew automatically.")
    pdf.line(LEFT, y - 13 * mm, RIGHT, y - 13 * mm)

    # --- totals ----------------------------------------------------------------
    y -= 22 * mm
    label_x = RIGHT - 60 * mm
    rows = [("Subtotal", _money(net)), (f"VAT {rate}%", _money(vat))]
    if discount:
        rows.insert(0, (_text(f"Promo {order.promo_code}"), f"- {_money(discount)}"))
    for label, value in rows:
        pdf.setFont("Helvetica", 10)
        pdf.setFillColor(MUTED)
        pdf.drawString(label_x, y, label)
        pdf.setFillColor(INK)
        pdf.drawRightString(RIGHT, y, value)
        y -= 5.5 * mm
    pdf.setStrokeColor(INK)
    pdf.setLineWidth(0.9)
    pdf.line(label_x, y + 2.5 * mm, RIGHT, y + 2.5 * mm)
    y -= 3 * mm
    pdf.setFont("Helvetica-Bold", 13)
    pdf.setFillColor(INK)
    pdf.drawString(label_x, y, "Total")
    pdf.drawRightString(RIGHT, y, _money(total))

    # --- how to pay ------------------------------------------------------------
    y -= 18 * mm
    pdf.setFillColor(ACCENT)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(LEFT, y, "PAYMENT")
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica", 10)
    if paid:
        y -= 5.5 * mm
        pdf.drawString(LEFT, y, "Paid in full. Thank you!")
    else:
        rows = [("Amount", _money(total)), ("Beneficiary", PAYMENT_BENEFICIARY or COMPANY_NAME)]
        if PAYMENT_IBAN:
            rows.append(("IBAN", PAYMENT_IBAN))
        rows.append(("Reference", invoice.invoice_number))
        for label, value in rows:
            y -= 5.5 * mm
            pdf.setFillColor(MUTED)
            pdf.drawString(LEFT, y, label)
            pdf.setFillColor(INK)
            pdf.setFont("Helvetica-Bold", 10)
            pdf.drawString(LEFT + 28 * mm, y, _text(value))
            pdf.setFont("Helvetica", 10)
        y -= 7 * mm
        pdf.setFillColor(MUTED)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(
            LEFT, y, "Please pay by bank transfer and use the invoice number as the payment reference: that is how we match it."
        )
        pdf.drawString(LEFT, y - 4.4 * mm, "Your plan starts once the payment has been matched (payments are processed daily).")

    # --- footer ----------------------------------------------------------------
    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(0.6)
    pdf.line(LEFT, 22 * mm, RIGHT, 22 * mm)
    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(MUTED)
    pdf.drawString(LEFT, 17 * mm, _text(f"{COMPANY_NAME} \u00b7 Questions about this invoice: {SUPPORT_EMAIL}"))
    pdf.drawRightString(RIGHT, 17 * mm, "Page 1 of 1")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
