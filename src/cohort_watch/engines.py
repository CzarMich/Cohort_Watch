import json
from pathlib import Path
from datetime import datetime
from io import BytesIO
from reportlab.pdfgen import canvas

def run_aql(job_name: str, mock_path: Path = Path('data/mock/openehr_results.json')) -> list[dict]:
    """Return mock results if file exists, else a tiny hard-coded list."""
    if mock_path.exists():
        return json.loads(mock_path.read_text(encoding='utf-8'))
    return [
        {"patient_id": "p001", "icd10": "U07.1", "timestamp": datetime.utcnow().isoformat()+'Z'},
        {"patient_id": "p002", "icd10": "A15.0", "timestamp": datetime.utcnow().isoformat()+'Z'}
    ]

def to_csv_bytes(rows: list[dict]) -> bytes:
    if not rows:
        return b""
    keys = list({k for row in rows for k in row.keys()})
    out = [",".join(keys)]
    for r in rows:
        out.append(",".join(str(r.get(k, "")) for k in keys))
    return ("\n".join(out)).encode("utf-8"")

def pdf_summary_bytes(rows: list[dict]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(595,842))
    c.setTitle("Cohort_Watch Summary")
    c.drawString(40, 800, "Cohort_Watch – Summary Report")
    c.drawString(40, 780, f"Records: {len(rows)}")
    c.showPage()
    c.save()
    return buf.getvalue()
