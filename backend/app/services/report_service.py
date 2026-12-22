import io
from typing import List, Dict, Any
import pandas as pd
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from app.config.settings import settings


def generate_csv_bytes(rows: List[Dict[str, Any]]) -> bytes:
    if not rows:
        df = pd.DataFrame(columns=[
            "Employee ID", "Employee Name", "Department", "Total Claimed (INR)",
            "Eligible Amount (INR)", "Approved Amount (INR)", "Rejected Amount (INR)",
            "Pending Amount (INR)", "Policy Violations", "Duplicate Claims", "Approval Status"
        ])
    else:
        df = pd.DataFrame(rows)
    return df.to_csv(index=False).encode("utf-8-sig")


def generate_pdf_bytes(rows: List[Dict[str, Any]], title: str = "Monthly Expense Report") -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"<b>{settings.COMPANY_NAME}</b> — ClaimGuard AI", styles["Title"]))
    elements.append(Paragraph(f"{title} | GSTIN: {settings.COMPANY_GSTIN} | Reference Date: {settings.REFERENCE_DATE}", styles["Normal"]))
    elements.append(Spacer(1, 14))

    if not rows:
        elements.append(Paragraph("No expense claims match the selected filters.", styles["Normal"]))
    else:
        headers = [
            "Emp ID", "Employee", "Dept", "Claimed", "Eligible",
            "Approved", "Rejected", "Pending", "Violations", "Duplicates", "Status"
        ]
        table_data = [headers]
        for r in rows:
            table_data.append([
                str(r.get("Employee ID", "")),
                str(r.get("Employee Name", "")),
                str(r.get("Department", "")),
                f"{r.get('Total Claimed (INR)', 0):.2f}",
                f"{r.get('Eligible Amount (INR)', 0):.2f}",
                f"{r.get('Approved Amount (INR)', 0):.2f}",
                f"{r.get('Rejected Amount (INR)', 0):.2f}",
                f"{r.get('Pending Amount (INR)', 0):.2f}",
                str(r.get("Policy Violations", 0)),
                str(r.get("Duplicate Claims", 0)),
                str(r.get("Approval Status", "")),
            ])
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (3, 1), (9, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
