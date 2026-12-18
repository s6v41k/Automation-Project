"""The certificate of completion as a PDF (A4 landscape) with a QR code to its check page."""

from io import BytesIO

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from app.config import COMPANY_NAME, FRONTEND_URL
from app.models import Certificate, Course

INK = colors.HexColor("#0b1b33")
MUTED = colors.HexColor("#5b6b82")
ACCENT = colors.HexColor("#0a86a8")
RULE = colors.HexColor("#c9d4e3")


def verification_url(code: str) -> str:
    return f"{FRONTEND_URL}/certificates/{code}"


def _text(value: str) -> str:
    # built-in PDF fonts: Western European text; anything else becomes '?', never an exception
    return value.encode("cp1252", "replace").decode("cp1252")


def _fit(pdf: canvas.Canvas, text: str, font: str, size: float, max_width: float, min_size: float = 16) -> float:
    while size > min_size and pdf.stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def render_certificate_pdf(certificate: Certificate, course: Course, lesson_count: int) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=landscape(A4), pageCompression=0)
    width, height = landscape(A4)
    pdf.setTitle(_text(f"Certificate: {course.title}"))
    pdf.setAuthor(_text(COMPANY_NAME))
    centre = width / 2

    # drawing-sheet frame: thin outer rule, heavier inner rule, accent corner ticks
    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(0.8)
    pdf.rect(8 * mm, 8 * mm, width - 16 * mm, height - 16 * mm)
    pdf.setStrokeColor(INK)
    pdf.setLineWidth(2)
    pdf.rect(13 * mm, 13 * mm, width - 26 * mm, height - 26 * mm)
    pdf.setStrokeColor(ACCENT)
    pdf.setLineWidth(3)
    tick = 12 * mm
    for x, y, dx, dy in (
        (13 * mm, 13 * mm, 1, 1),
        (width - 13 * mm, 13 * mm, -1, 1),
        (13 * mm, height - 13 * mm, 1, -1),
        (width - 13 * mm, height - 13 * mm, -1, -1),
    ):
        pdf.line(x, y, x + dx * tick, y)
        pdf.line(x, y, x, y + dy * tick)

    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(centre, height - 36 * mm, "LoopCasts")
    pdf.setFillColor(ACCENT)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawCentredString(centre, height - 48 * mm, "C E R T I F I C A T E   O F   C O M P L E T I O N")

    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 12)
    pdf.drawCentredString(centre, height - 68 * mm, "This certifies that")

    name = _text(certificate.name)
    pdf.setFillColor(INK)
    size = _fit(pdf, name, "Helvetica-Bold", 38, width - 70 * mm)
    pdf.setFont("Helvetica-Bold", size)
    pdf.drawCentredString(centre, height - 86 * mm, name)
    pdf.setStrokeColor(ACCENT)
    pdf.setLineWidth(1)
    pdf.line(centre - 55 * mm, height - 91 * mm, centre + 55 * mm, height - 91 * mm)

    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 12)
    pdf.drawCentredString(centre, height - 105 * mm, "has successfully completed the course")

    title_lines = simpleSplit(_text(course.title), "Helvetica-Bold", 24, width - 80 * mm)[:2]
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 24)
    y = height - 120 * mm
    for line in title_lines:
        pdf.drawCentredString(centre, y, line)
        y -= 10 * mm

    facts = [f"{lesson_count} lesson{'s' if lesson_count != 1 else ''}"]
    if course.total_duration:
        hours, minutes = divmod(course.total_duration, 60)
        facts.append(f"{hours}h {minutes:02d}m of video" if hours else f"{minutes} min of video")
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 11)
    pdf.drawCentredString(centre, y - 2 * mm, "  \u00b7  ".join(facts))

    # bottom row: date, issuer, verification
    base = 26 * mm
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(30 * mm, base + 5 * mm, certificate.issued_at.strftime("%d %B %Y"))
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(30 * mm, base, "Date of issue")
    pdf.drawCentredString(centre, base, _text(COMPANY_NAME))

    url = verification_url(certificate.code)
    widget = qr.QrCodeWidget(url)
    x0, y0, x1, y1 = widget.getBounds()
    size_mm = 24 * mm
    drawing = Drawing(size_mm, size_mm, transform=[size_mm / (x1 - x0), 0, 0, size_mm / (y1 - y0), 0, 0])
    drawing.add(widget)
    qr_x = width - 30 * mm - size_mm
    renderPDF.draw(drawing, pdf, qr_x, base - 2 * mm)
    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(MUTED)
    pdf.drawRightString(qr_x - 4 * mm, base + 12 * mm, "Verify this certificate")
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(INK)
    pdf.drawRightString(qr_x - 4 * mm, base + 6 * mm, certificate.code)
    pdf.setFont("Helvetica", 7)
    pdf.setFillColor(MUTED)
    pdf.drawRightString(qr_x - 4 * mm, base, _text(url))

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
