import logging
import smtplib
from email.mime.text import MIMEText
from pathlib import Path

from sqlalchemy.orm import Session

from app import crud
from app.core.config import settings
from app.db import engine

logger = logging.getLogger(__name__)

_OUTBOX_LOG = Path(__file__).resolve().parents[2] / "outbox.log"


def build_payment_success_email(
    *,
    to_email: str,
    subscription_id: int,
    tier_name: str,
    period: str,
    amount: float,
    currency: str,
) -> tuple[str, str]:
    subject = "Payment succeeded - your subscription is active"
    body = (
        f"Hello!\n\n"
        f"We successfully received your payment for subscription #{subscription_id}.\n"
        f"Tier: {tier_name}\n"
        f"Period: {period}\n"
        f"Amount: {amount:.2f} {currency.upper()}\n\n"
        f"Thank you for using our service!"
    )
    return subject, body


def build_cancellation_email(
    *,
    to_email: str,
    subscription_id: int,
    tier_name: str,
    period: str,
) -> tuple[str, str]:
    subject = "Subscription cancelled"
    body = (
        f"Hello!\n\n"
        f"Your subscription #{subscription_id} has been cancelled.\n"
        f"Tier: {tier_name}\n"
        f"Period: {period}\n\n"
        f"If this was a mistake, you can create a new subscription anytime."
    )
    return subject, body


def _send_via_smtp(*, to_email: str, subject: str, body: str) -> None:
    if not settings.SMTP_HOST:
        raise RuntimeError("SMTP_HOST is not configured")

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to_email

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD or "")
        smtp.sendmail(settings.EMAIL_FROM, [to_email], msg.as_string())


def send_email_now(*, to_email: str, subject: str, body: str) -> None:
    with Session(engine) as session:
        crud.log_email(session, to=to_email, subject=subject, body=body)

    try:
        with open(_OUTBOX_LOG, "a", encoding="utf-8") as file:
            file.write(f"TO: {to_email}\nSUBJECT: {subject}\n{body}\n---\n")
    except OSError as exc:
        logger.warning("Cannot write outbox log at %s: %s", _OUTBOX_LOG, exc)

    try:
        if settings.SMTP_HOST:
            _send_via_smtp(to_email=to_email, subject=subject, body=body)
            logger.info("Email sent via SMTP to=%s", to_email)
        else:
            logger.info("Email stored in log only (SMTP not configured), to=%s", to_email)
    except Exception as exc:
        logger.exception("Email sending failed to=%s: %s", to_email, exc)
