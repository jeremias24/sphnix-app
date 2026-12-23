# Sends plain-text email over SMTP. Without SMTP_HOST (dev), the message is printed to
# the container log instead: `docker logs sphnix-api` shows the code.

import asyncio
import smtplib
from email.message import EmailMessage

from core.config import settings


class MailUnavailable(Exception):
    pass


def _send_sync(message: EmailMessage) -> None:
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_STARTTLS:
            smtp.starttls()
        if settings.SMTP_USER:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(message)


async def send(to: str, subject: str, body: str) -> None:
    if not settings.SMTP_HOST:
        print(f"[mail] (dev, not sent) to={to} subject={subject!r}\n{body}")
        return
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        # smtplib blocks; run it off the event loop.
        await asyncio.to_thread(_send_sync, message)
    except (OSError, smtplib.SMTPException) as exc:
        raise MailUnavailable(f"SMTP: {type(exc).__name__}: {exc}") from exc
