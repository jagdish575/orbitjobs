import json
import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from functools import lru_cache
from html import escape
from pathlib import Path
from string import Template
from typing import Protocol

from app.core.config import get_settings

_log = logging.getLogger(__name__)
_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = _ROOT / "templates" / "email"
LOCALES = _ROOT / "locales"


@dataclass
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str


@lru_cache
def _subjects(locale: str) -> dict[str, str]:
    path = LOCALES / f"{locale}.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("email_subjects", {})


def render(template: str, locale: str, context: dict[str, str]) -> OutgoingEmail:
    subject = _subjects(locale).get(template) or _subjects("en")[template]
    text = Template((TEMPLATES / f"{template}.txt").read_text()).substitute(context)
    safe = {k: escape(v) for k, v in context.items()}
    body = Template((TEMPLATES / f"{template}.html").read_text()).substitute(safe)
    layout = Template((TEMPLATES / "_layout.html").read_text())
    html = layout.substitute(subject=escape(subject), body=body)
    return OutgoingEmail(to="", subject=subject, text=text, html=html)


class EmailSender(Protocol):
    def send(self, to: str, template: str, locale: str, context: dict[str, str]) -> None: ...


class SmtpEmailSender:
    def send(self, to: str, template: str, locale: str, context: dict[str, str]) -> None:
        s = get_settings()
        mail = render(template, locale, context)
        msg = EmailMessage()
        msg["From"] = s.SMTP_FROM
        msg["To"] = to
        msg["Subject"] = mail.subject
        msg.set_content(mail.text)
        msg.add_alternative(mail.html, subtype="html")
        try:
            with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=10) as smtp:
                if s.SMTP_USE_TLS:
                    smtp.starttls(context=ssl.create_default_context())
                if s.SMTP_USER:
                    smtp.login(s.SMTP_USER, s.SMTP_PASSWORD)
                smtp.send_message(msg)
        except (OSError, smtplib.SMTPException):
            # Delivery tracking with retries arrives with the Phase 3 notification engine.
            _log.exception("email delivery failed", extra={"context": {"template": template}})


@dataclass
class FakeEmailSender:
    """Test double: renders real templates and records them."""

    messages: list[OutgoingEmail] = field(default_factory=list)

    def send(self, to: str, template: str, locale: str, context: dict[str, str]) -> None:
        mail = render(template, locale, context)
        mail.to = to
        self.messages.append(mail)

    def last(self, to: str) -> OutgoingEmail:
        matches = [m for m in self.messages if m.to == to]
        assert matches, f"no mail to {to}"
        return matches[-1]


_smtp = SmtpEmailSender()


def get_email_sender() -> EmailSender:
    return _smtp
