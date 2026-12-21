import re
import smtplib

from email.message import EmailMessage

from src.assistant.config import (
    EMAIL_PROVIDER,
    SMTP_HOST,
    SMTP_PORT,
    SMTP_USERNAME,
    SMTP_PASSWORD,
    EMAIL_FROM,
)


def validate_email(address: str) -> bool:
    if not isinstance(address, str):
        return False

    address = address.strip()

    return bool(
        re.fullmatch(
            r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
            r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
            address,
        )
    )


def send_email(
    recipient: str,
    subject: str,
    body: str,
) -> dict:

    if not validate_email(recipient):
        raise ValueError("Invalid recipient email address.")

    if not subject or not subject.strip():
        raise ValueError("Email subject cannot be empty.")

    if not body or not body.strip():
        raise ValueError("Email body cannot be empty.")

    if EMAIL_PROVIDER.lower() != "smtp":
        raise RuntimeError(
            "Email is not configured. "
            "Set EMAIL_PROVIDER=smtp in your .env file."
        )

    if not all([
        SMTP_HOST,
        SMTP_PORT,
        SMTP_USERNAME,
        SMTP_PASSWORD,
        EMAIL_FROM,
    ]):
        raise RuntimeError(
            "SMTP configuration is incomplete. "
            "Check your local .env file."
        )

    if not validate_email(EMAIL_FROM):
        raise RuntimeError(
            "EMAIL_FROM is not a valid email address."
        )

    message = EmailMessage()

    message["From"] = EMAIL_FROM
    message["To"] = recipient.strip()
    message["Subject"] = subject.strip()

    message.set_content(body.strip())

    try:
        with smtplib.SMTP(
            SMTP_HOST,
            SMTP_PORT,
            timeout=30,
        ) as server:

            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(
                SMTP_USERNAME,
                SMTP_PASSWORD,
            )

            server.send_message(message)

        return {
            "success": True,
            "recipient": recipient.strip(),
            "subject": subject.strip(),
            "message": "Email sent successfully.",
        }

    except smtplib.SMTPException as exc:
        raise RuntimeError(
            f"Email delivery failed: {exc}"
        ) from exc

    except OSError as exc:
        raise RuntimeError(
            f"Could not connect to the email server: {exc}"
        ) from exc