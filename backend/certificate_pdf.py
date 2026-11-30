from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.utils import simpleSplit
import io, os
from flask import make_response

def build_certificate_pdf(student_name, course_title, school_name, certificate_code, issued_at):
    buffer = io.BytesIO()
    page = landscape(A4)
    pdf = canvas.Canvas(buffer, pagesize=page)
    width, height = page
    pdf.setFillColor(HexColor("#f7f8ff"))
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setStrokeColor(HexColor("#5365e8"))
    pdf.setLineWidth(5)
    pdf.rect(24, 24, width-48, height-48, fill=0, stroke=1)
    pdf.setStrokeColor(HexColor("#cbd2ff"))
    pdf.setLineWidth(1)
    pdf.rect(34, 34, width-68, height-68, fill=0, stroke=1)
    pdf.setFillColor(HexColor("#5365e8"))
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(width/2, height-92, (school_name or "LEARNSPACE").upper()[:80])
    pdf.setFillColor(HexColor("#1c2945"))
    pdf.setFont("Helvetica-Bold", 31)
    pdf.drawCentredString(width/2, height-150, "CERTIFICATE OF COMPLETION")
    pdf.setFillColor(HexColor("#68758d"))
    pdf.setFont("Helvetica", 13)
    pdf.drawCentredString(width/2, height-190, "This certificate is proudly presented to")
    pdf.setFillColor(HexColor("#5365e8"))
    pdf.setFont("Helvetica-Bold", 27)
    pdf.drawCentredString(width/2, height-235, (student_name or "Student")[:100])
    pdf.setStrokeColor(HexColor("#b9c2f5"))
    pdf.line(width*.25, height-250, width*.75, height-250)
    pdf.setFillColor(HexColor("#68758d"))
    pdf.setFont("Helvetica", 13)
    pdf.drawCentredString(width/2, height-286, "for successfully completing the course")
    pdf.setFillColor(HexColor("#1c2945"))
    pdf.setFont("Helvetica-Bold", 21)
    lines = simpleSplit(course_title or "Course", "Helvetica-Bold", 21, width*.72)
    y = height-322
    for line in lines[:2]:
        pdf.drawCentredString(width/2, y, line[:140])
        y -= 27
    pdf.setFillColor(HexColor("#68758d"))
    pdf.setFont("Helvetica", 10)
    pdf.drawString(62, 86, f"Certificate ID: {certificate_code}")
    pdf.drawString(62, 68, f"Issued: {issued_at}")
    pdf.setFillColor(HexColor("#5365e8"))
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawRightString(width-62, 77, "Verify this certificate online")
    pdf.setFillColor(HexColor("#68758d"))
    pdf.setFont("Helvetica", 8)
    pdf.drawRightString(width-62, 60, f"/api/certificates/verify/{certificate_code}")
    pdf.save()
    buffer.seek(0)
    return buffer.getvalue()
