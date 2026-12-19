"""The credit note that goes with a refund: the amounts of the invoice it reverses, as negatives.

Same look and the same rules as the invoice (app/invoice_pdf.py): it prints what is in the
database row, and seller lines that aren't configured are left off.
"""

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.config import (
    COMPANY_ADDRESS,
    COMPANY_NAME,
    COMPANY_REG_NUMBER,
    COMPANY_VAT_NUMBER,
    SUPPORT_EMAIL,
)
from app.invoice_pdf import ACCENT, INK, LEFT, MUTED, RIGHT, RULE, _money, _text
from app.models import Invoice, Order


def credit_note_number(invoice: Invoice) -> str:
    return f"CN-{invoice.invoice_number}"


def credit_amounts(invoice: Invoice) -> tuple[float, float, float]:
    """(net, VAT, total) refunded. A partial refund takes the same share of net and VAT."""
    net, vat = float(invoice.amount), float(invoice.vat_amount)
    total = round(net + vat, 2)
    refunded = float(invoice.refund_amount) if invoice.refund_amount is not None else total
    share = refunded / total if total else 0
    net_part = round(net * share, 2)
    return net_part, round(refunded - net_part, 2), round(refunded, 2)


def render_credit_note_pdf(order: Order, invoice: Invoice) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4, pageCompression=0)
    number = credit_note_number(invoice)
    pdf.setTitle(_text(f"Credit note {number}"))
    pdf.setAuthor(_text(COMPANY_NAME))
    _width, height = A4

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
    pdf.setFont("Helvetica-Bold", 24)
    pdf.drawRightString(RIGHT, y, "CREDIT NOTE")
    issued = invoice.refunded_at.strftime("%d %B %Y") if invoice.refunded_at else ""
    facts = [
        ("Credit note number", number),
        ("Date", issued),
        ("Refers to invoice", invoice.invoice_number),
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

    y = min(line_y, fact_y) - 12 * mm
    pdf.setFillColor(ACCENT)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(LEFT, y, "CREDITED TO")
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

    net, vat, total = credit_amounts(invoice)
    full = total >= round(float(invoice.amount) + float(invoice.vat_amount), 2)
    rate = round(float(invoice.vat_amount) / float(invoice.amount) * 100) if float(invoice.amount) else 0

    y -= 14 * mm
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(LEFT, y, "DESCRIPTION")
    pdf.drawRightString(RIGHT, y, "AMOUNT (EXCL. VAT)")
    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(0.6)
    pdf.line(LEFT, y - 2.5 * mm, RIGHT, y - 2.5 * mm)
    y -= 9 * mm
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(LEFT, y, _text(f"Refund: LoopCasts {order.product.capitalize()} plan"))
    pdf.drawRightString(RIGHT, y, f"- {_money(net)}")
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(MUTED)
    pdf.drawString(LEFT, y - 4.8 * mm, "Full refund of the invoice" if full else "Partial refund: the part of the plan period not used")
    pdf.line(LEFT, y - 9 * mm, RIGHT, y - 9 * mm)

    y -= 18 * mm
    label_x = RIGHT - 60 * mm
    for label, value in (("Subtotal", f"- {_money(net)}"), (f"VAT {rate}%", f"- {_money(vat)}")):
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
    pdf.drawString(label_x, y, "Total credited")
    pdf.drawRightString(RIGHT, y, f"- {_money(total)}")

    y -= 14 * mm
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(MUTED)
    pdf.drawString(LEFT, y, "The amount goes back to the way you paid. This credit note reverses the invoice above, in whole or in part.")

    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(0.6)
    pdf.line(LEFT, 22 * mm, RIGHT, 22 * mm)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(LEFT, 17 * mm, _text(f"{COMPANY_NAME} \u00b7 Questions: {SUPPORT_EMAIL}"))
    pdf.drawRightString(RIGHT, 17 * mm, "Page 1 of 1")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
