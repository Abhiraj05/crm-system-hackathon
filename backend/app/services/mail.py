import smtplib
from email.message import EmailMessage

from fastapi import HTTPException

from app.core.config import settings


def send_email(recipient: str, subject: str, body: str) -> None:
    """Send an approved message through configured SMTP or report delivery failure."""
    if not settings.smtp_host or not settings.smtp_from:
        raise HTTPException(status_code=503, detail="SMTP delivery is not configured")
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(status_code=502, detail=f"Email delivery failed: {exc}") from exc

