import os

def send_with_attachments(to_emails: list[str], subject: str, attachments: list[tuple[str, bytes, str]]):
    # Dual mode: if EMAIL_TEST_MODE=true, just log paths; otherwise you'd implement SMTP.
    test_mode = os.getenv("EMAIL_TEST_MODE", "true").lower() == "true"
    if test_mode:
        print(f"[EMAIL TEST MODE] To={to_emails} Subject={subject} Attachments={[name for name,_,_ in attachments]}")
        return True
    # TODO: implement real SMTP if needed
    print("[EMAIL SMTP] (stub)")
    return True
