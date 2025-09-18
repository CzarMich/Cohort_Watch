import os, smtplib, ssl
from typing import List, Tuple
from email.message import EmailMessage

SMTP_HOST = os.getenv("EMAIL_HOST", "")
SMTP_PORT = int(os.getenv("EMAIL_PORT", "587"))
SMTP_USER = os.getenv("EMAIL_USER", "")
SMTP_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
SMTP_TLS = os.getenv("EMAIL_TLS", "true").lower() in ("1","true","yes")
SMTP_SENDER = os.getenv("EMAIL_SENDER", SMTP_USER or "no-reply@example.com")

def send_with_attachments(to_emails: List[str], subject: str, body: str, files: List[Tuple[str, bytes]]):
    if not to_emails:
        # allow a default recipient list from env for testing
        default_rcpts = [e.strip() for e in os.getenv("EMAIL_RECIPIENTS","").split(",") if e.strip()]
        to_emails = default_rcpts
    if not to_emails:
        print("[EMAIL] No recipients specified; skipping send.")
        return False

    msg = EmailMessage()
    msg["From"] = SMTP_SENDER
    msg["To"] = ", ".join(to_emails)
    msg["Subject"] = subject
    msg.set_content(body)

    for fname, fbytes in files or []:
        maintype, subtype = "application", "octet-stream"
        msg.add_attachment(fbytes, maintype=maintype, subtype=subtype, filename=fname)

    if not SMTP_HOST:
        print("[EMAIL] SMTP not configured (EMAIL_HOST missing); skipping actual send.")
        return False

    context = ssl.create_default_context()
    if SMTP_TLS:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls(context=context)
            if SMTP_USER and SMTP_PASSWORD:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context) as server:
            if SMTP_USER and SMTP_PASSWORD:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)

    print(f"[EMAIL] Sent to {to_emails}, subject='{subject}', attachments={[n for n,_ in files or []]}")
    return True
