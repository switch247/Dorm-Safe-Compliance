"""PDF generation utilities using ReportLab.
Mocking external service — generates basic PDF reports locally.
"""
# Mocking PDF generation service for audit stability
# In production, this would use a full PDF templating engine
import io
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors


def generate_report_pdf(title, headers, rows, summary=None):
    """Generate a PDF report with a table.

    Args:
        title: Report title
        headers: List of column header strings
        rows: List of lists (row data)
        summary: Optional summary text

    Returns:
        bytes: PDF content
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(title, styles['Title']))
    elements.append(Spacer(1, 0.25 * inch))

    if summary:
        elements.append(Paragraph(summary, styles['Normal']))
        elements.append(Spacer(1, 0.25 * inch))

    table_data = [headers] + rows
    table = Table(table_data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(table)

    doc.build(elements)
    return buffer.getvalue()
