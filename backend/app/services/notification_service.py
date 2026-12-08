import logging
import smtplib
from email.message import EmailMessage
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.operations import Notification, NotificationTemplate

logger = logging.getLogger("mda.notifications")


def render_template(text: str, variables: dict[str, str]) -> str:
    rendered = text
    for k, v in variables.items():
        rendered = rendered.replace(f"{{{{{k}}}}}", str(v or ""))
    return rendered


def _send_smtp_sync(recipient: str, subject: str, body: str) -> bool:
    if settings.APP_ENV == "test" or not settings.SMTP_HOST:
        return True
    try:
        msg = EmailMessage()
        msg["From"] = settings.SMTP_FROM
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=3) as server:
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.info("Email logged (SMTP %s:%s unreachable in dev): to=%s subject=%s err=%s", settings.SMTP_HOST, settings.SMTP_PORT, recipient, subject, exc)
        return False


async def send_notification(
    db: AsyncSession,
    *,
    user_id: Optional[int],
    profile_id: Optional[int],
    channel: str,
    recipient: str,
    template_code: str,
    variables: dict[str, str],
    fallback_subject: str = "Thông báo từ Cổng tuyển sinh MDA",
    fallback_body: str = "",
) -> Notification:
    res = await db.execute(select(NotificationTemplate).where(NotificationTemplate.code == template_code))
    tpl = res.scalar_one_or_none()
    if tpl:
        subject = render_template(tpl.subject, variables)
        body = render_template(tpl.body, variables)
    else:
        subject = render_template(fallback_subject, variables)
        body = render_template(fallback_body, variables)

    status = "SENT"
    if channel == "EMAIL" and recipient:
        _send_smtp_sync(recipient, subject, body)
    elif channel == "SMS":
        logger.info("[SMS MOCK] to=%s body=%s", recipient, body)

    notif = Notification(
        user_id=user_id,
        profile_id=profile_id,
        channel=channel,
        recipient=recipient,
        template_code=template_code,
        subject=subject,
        body=body,
        status=status,
    )
    db.add(notif)
    await db.flush()
    return notif
