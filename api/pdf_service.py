"""Render printable certificates without external resources."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from models import Certificate


@lru_cache(maxsize=1)
def certificate_font() -> str:
    for path in (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    ):
        if path.exists():
            pdfmetrics.registerFont(TTFont("CertificateText", str(path)))
            return "CertificateText"
    return "Helvetica"


def render_certificate(row: Certificate) -> bytes:
    output = BytesIO()
    width, height = landscape(A4)
    page = canvas.Canvas(output, pagesize=(width, height), pageCompression=1)
    font = certificate_font()
    page.setTitle("Certificate of completion")
    page.setStrokeColor(colors.HexColor("#1d4b71"))
    page.setLineWidth(2)
    page.rect(35, 35, width - 70, height - 70, stroke=1, fill=0)
    page.setFillColor(colors.HexColor("#163650"))

    def center(text: str, size: int, y: float) -> float:
        page.setFont(font, size)
        for line in simpleSplit(text, font, size, width - 150):
            page.drawCentredString(width / 2, y, line)
            y -= size * 1.25
        return y

    center("Certificate of completion", 34, height - 115)
    y = center(row.student_name, 26, height - 190)
    y = center("has successfully completed", 15, y - 18)
    center(row.course_title, 23, y - 10)
    center(row.issued_at.strftime("%d %B %Y"), 14, 118)
    center(f"Verification code  {row.code}", 12, 87)
    page.showPage()
    page.save()
    return output.getvalue()
