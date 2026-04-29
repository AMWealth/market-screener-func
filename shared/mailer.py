"""Отправка email с вложением через SMTP."""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Iterable

from .config import SMTPConfig

log = logging.getLogger(__name__)


def send_with_attachment(
    cfg: SMTPConfig,
    *,
    subject: str,
    body_text: str,
    body_html: str | None,
    attachment_bytes: bytes,
    attachment_name: str,
    attachment_mime: tuple[str, str] = ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    recipients: Iterable[str] | None = None,
) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.sender
    to_list = list(recipients) if recipients else cfg.recipients
    msg["To"] = ", ".join(to_list)

    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    msg.add_attachment(
        attachment_bytes,
        maintype=attachment_mime[0],
        subtype=attachment_mime[1],
        filename=attachment_name,
    )

    if cfg.use_tls:
        ctx = ssl.create_default_context()
        with smtplib.SMTP(cfg.host, cfg.port, timeout=30) as s:
            s.starttls(context=ctx)
            s.login(cfg.user, cfg.password)
            s.send_message(msg, from_addr=cfg.sender, to_addrs=to_list)
    else:
        with smtplib.SMTP_SSL(cfg.host, cfg.port, timeout=30) as s:
            s.login(cfg.user, cfg.password)
            s.send_message(msg, from_addr=cfg.sender, to_addrs=to_list)

    log.info("Email sent to %d recipients (subject=%r)", len(to_list), subject)
