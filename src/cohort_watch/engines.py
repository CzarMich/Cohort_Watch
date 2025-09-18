import csv, io, hashlib, os
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

def to_csv_bytes(rows, headers=None) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    if headers: w.writerow(headers)
    for r in rows: w.writerow(r)
    return buf.getvalue().encode()

def pdf_summary_bytes(title: str, rows_count: int) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, 800, title)
    c.setFont("Helvetica", 12)
    c.drawString(72, 770, f"Row count: {rows_count}")
    c.showPage()
    c.save()
    return buf.getvalue()

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def run_aql(aql: str) -> list[tuple]:
    # Placeholder execution. For demo, return 3 rows.
    return [("patient-001","U07.1","2025-08-07T08:00:00Z"),
            ("patient-002","U07.1","2025-08-07T09:00:00Z"),
            ("patient-003","U07.1","2025-08-07T10:00:00Z")]
