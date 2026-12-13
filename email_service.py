import smtplib
import ssl
from email.message import EmailMessage

import config

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # SSL port


def email_configured():
    """True only if both Gmail address and App Password are set."""
    return bool(config.SMTP_USER and config.SMTP_PASSWORD)


def send_email(to_address, subject, body):
    """Sends a plain-text email. Returns (ok, message). Never raises."""
    if not email_configured():
        return False, "Email not configured (SMTP_USER / SMTP_PASSWORD missing)."
    if not to_address:
        return False, "No recipient address."

    msg = EmailMessage()
    msg["From"] = config.SMTP_USER
    msg["To"] = to_address
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=context, timeout=20) as server:
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(msg)
        return True, "Sent"
    except smtplib.SMTPAuthenticationError:
        return False, "Gmail rejected the login (check the App Password)."
    except Exception as e:
        return False, f"Email failed: {type(e).__name__}"