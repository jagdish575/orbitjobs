"""Email rendering and SMTP delivery.

Every user-facing email is built from short blocks whose words come from
app/locales/<locale>.json (30 locales, machine-made outside English). Context values are escaped
before they reach HTML. Transactional emails (account and security) are sent straight away by
EmailSender; alerts and digests go through the queue in app.notifications."""

import json
import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

_log = logging.getLogger(__name__)
_ROOT = Path(__file__).resolve().parents[1]
LOCALES = _ROOT / "locales"
RTL = {"ar", "ur"}

# Account and security mail: never blocked by preferences, no unsubscribe link.
TRANSACTIONAL = {
    "verify_email",
    "reset_password",
    "account_exists",
    "password_changed",
    "account_deleted",
    "newsletter_confirm",
    "contact_received",
    "welcome",
    "company_verified",
    "company_rejected",
    "recruiter_invite",
}

# (block, *args). Blocks: greeting · p <key> · button <key> <link field> · paste <link field>
# · small <key> · small_link <key> <link field> · steps <key>... · jobs · reason
TEMPLATES: dict[str, list[tuple]] = {
    "verify_email": [
        ("greeting",),
        ("p", "intro"),
        ("button", "cta", "link"),
        ("paste", "link"),
        ("small", "note"),
    ],
    "account_exists": [
        ("greeting",),
        ("p", "intro"),
        ("button", "cta", "login_link"),
        ("small_link", "reset", "reset_link"),
        ("small", "note"),
    ],
    "reset_password": [
        ("greeting",),
        ("p", "intro"),
        ("button", "cta", "link"),
        ("paste", "link"),
        ("small", "note"),
    ],
    "password_changed": [("greeting",), ("p", "intro"), ("small_link", "note", "reset_link")],
    "account_deleted": [("greeting",), ("p", "intro")],
    "newsletter_confirm": [
        ("p", "intro"),
        ("button", "cta", "link"),
        ("paste", "link"),
        ("small", "note"),
    ],
    "welcome": [
        ("greeting",),
        ("p", "intro"),
        ("steps", "step1", "step2", "step3"),
        ("button", "cta", "link"),
    ],
    "job_alert": [("greeting",), ("p", "intro"), ("jobs",), ("button", "cta", "link")],
    "digest_daily": [("greeting",), ("p", "intro"), ("jobs",), ("button", "cta", "link")],
    "digest_weekly": [("greeting",), ("p", "intro"), ("jobs",), ("button", "cta", "link")],
    "profile_reminder": [("greeting",), ("p", "intro"), ("button", "cta", "link")],
    "company_verified": [("greeting",), ("p", "intro"), ("button", "cta", "link")],
    "company_rejected": [("greeting",), ("p", "intro"), ("reason",), ("button", "cta", "link")],
    "recruiter_invite": [
        ("p", "intro"),
        ("button", "cta", "link"),
        ("paste", "link"),
        ("small", "expires"),
        ("small", "ignore"),
    ],
}

_BUTTON = (
    "background:#2563FF;color:#fff;padding:10px 18px;border-radius:8px;"
    "text-decoration:none;display:inline-block"
)


@dataclass
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str
    headers: dict[str, str] = field(default_factory=dict)


@lru_cache
def _strings(locale: str) -> dict:
    path = LOCALES / f"{locale}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _word(locale: str, group: str, key: str) -> str:
    value = _strings(locale).get(group, {}).get(key)
    return value if value else _strings("en")[group][key]


class _Values(dict):
    def __missing__(self, key: str) -> str:
        return ""


def _fill(template: str, context: dict, html: bool) -> str:
    values = {
        k: (escape(str(v)) if html else str(v))
        for k, v in context.items()
        if not isinstance(v, list)
    }
    return template.format_map(_Values(values))


def _contact(context: dict) -> OutgoingEmail:
    subject = _strings("en")["internal"]["contact_received"]["subject"]
    text = (
        f"From: {context.get('name', '')} <{context.get('email', '')}>\n"
        f"Subject: {context.get('subject', '')}\n\n{context.get('message', '')}"
    )
    html = f'<pre style="white-space:pre-wrap;font-family:inherit">{escape(text)}</pre>'
    return OutgoingEmail(to="", subject=subject, text=text, html=_layout(html, subject, "en", ""))


_PAGE = (
    "margin:0;background:#f5f7fb;font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#0E1A3A"
)
_CARD = "background:#fff;border-radius:12px;padding:32px"
_MUTED = "font-size:13px;color:#64748b"


def _layout(body: str, subject: str, locale: str, footer: str) -> str:
    direction = "rtl" if locale in RTL else "ltr"
    return (
        f'<!doctype html><html lang="{escape(locale)}" dir="{direction}">'
        f'<head><meta charset="utf-8"><title>{escape(subject)}</title></head>'
        f'<body style="{_PAGE}">'
        '<table width="100%" cellpadding="0" cellspacing="0">'
        '<tr><td align="center" style="padding:32px 16px">'
        f'<table width="560" cellpadding="0" cellspacing="0" style="{_CARD}">'
        '<tr><td style="font-weight:700;font-size:18px;color:#0B1530;padding-bottom:16px">'
        "JobOrbit AI</td></tr>"
        f'<tr><td style="font-size:15px;line-height:1.6">{body}</td></tr>'
        f'<tr><td style="font-size:12px;color:#64748b;padding-top:24px">{footer}</td></tr>'
        "</table></td></tr></table></body></html>"
    )


def render(template: str, locale: str, context: dict) -> OutgoingEmail:
    if template == "contact_received":
        return _contact(context)
    if not _strings(locale):
        locale = "en"
    blocks = TEMPLATES[template]

    def word(key: str, html: bool) -> str:
        return _fill(_word(locale, template, key), context, html)

    def common(key: str, html: bool) -> str:
        return _fill(_word(locale, "common", key), context, html)

    html_parts: list[str] = []
    text_parts: list[str] = []
    for block, *args in blocks:
        if block == "greeting":
            if context.get("name"):
                html_parts.append(f"<p>{common('greeting', True)}</p>")
                text_parts.append(common("greeting", False))
        elif block == "p":
            html_parts.append(f"<p>{word(args[0], True)}</p>")
            text_parts.append(word(args[0], False))
        elif block == "button":
            url = str(context.get(args[1], ""))
            html_parts.append(
                f'<p><a href="{escape(url)}" style="{_BUTTON}">{word(args[0], True)}</a></p>'
            )
            text_parts.append(f"{word(args[0], False)}: {url}")
        elif block == "paste":
            url = str(context.get(args[0], ""))
            html_parts.append(f'<p style="{_MUTED}">{common("or_paste", True)} {escape(url)}</p>')
        elif block == "small":
            html_parts.append(f'<p style="{_MUTED}">{word(args[0], True)}</p>')
            text_parts.append(word(args[0], False))
        elif block == "small_link":
            url = str(context.get(args[1], ""))
            html_parts.append(
                f'<p style="{_MUTED}">{word(args[0], True)} '
                f'<a href="{escape(url)}">{escape(url)}</a></p>'
            )
            text_parts.append(f"{word(args[0], False)} {url}")
        elif block == "steps":
            items = "".join(f"<li>{word(k, True)}</li>" for k in args)
            html_parts.append(f"<ul>{items}</ul>")
            text_parts.extend(f"- {word(k, False)}" for k in args)
        elif block == "reason":
            if context.get("note"):
                html_parts.append(f"<p>{word('reason', True)}</p>")
                text_parts.append(word("reason", False))
        elif block == "jobs":
            rows, lines = [], []
            for job in context.get("jobs", []):
                where = " · ".join(
                    escape(str(job[k])) for k in ("company", "location") if job.get(k)
                )
                match = ""
                if job.get("match") is not None:
                    match = " — " + _fill(
                        _word(locale, "common", "match"), {"percent": job["match"]}, True
                    )
                rows.append(
                    f'<li style="margin-bottom:10px"><a href="{escape(str(job["url"]))}" '
                    f'style="color:#2563FF;font-weight:600">{escape(str(job["title"]))}</a><br>'
                    f'<span style="color:#64748b">{where}{match}</span></li>'
                )
                place = ", ".join(str(job[k]) for k in ("company", "location") if job.get(k))
                lines.append(f"- {job['title']} ({place}): {job['url']}")
            html_parts.append(f'<ul style="padding-inline-start:18px">{"".join(rows)}</ul>')
            text_parts.extend(lines)

    if template in TRANSACTIONAL:
        footer_html = escape(_word(locale, "common", "footer_account"))
        footer_text = _word(locale, "common", "footer_account")
    else:
        links = []
        for key, field_name in (
            ("unsubscribe", "unsubscribe_url"),
            ("preferences", "preferences_url"),
        ):
            if context.get(field_name):
                links.append((_word(locale, "common", key), str(context[field_name])))
        footer_html = escape(_word(locale, "common", "footer_requested")) + "".join(
            f' · <a href="{escape(url)}" style="color:#64748b">{escape(label)}</a>'
            for label, url in links
        )
        footer_text = _word(locale, "common", "footer_requested") + "".join(
            f"\n{label}: {url}" for label, url in links
        )
    # Names in subjects come from users (alert and company names): never let a line break or
    # control character reach a header.
    subject = " ".join(
        "".join(
            ch if ch.isprintable() else " "
            for ch in _fill(_word(locale, template, "subject"), context, False)
        ).split()
    )
    text = "\n\n".join(p for p in text_parts if p) + f"\n\n--\n{footer_text}\n"
    html = _layout("".join(html_parts), subject, locale, footer_html)
    return OutgoingEmail(to="", subject=subject, text=text, html=html)


def smtp_transport(mail: OutgoingEmail) -> None:
    """Hand one message to the configured SMTP server. Raises smtplib/OSError on failure, so the
    queue can tell temporary problems from permanent rejections."""
    s = get_settings()
    msg = EmailMessage()
    msg["From"] = s.SMTP_FROM
    msg["To"] = mail.to
    msg["Subject"] = mail.subject
    for name, value in mail.headers.items():
        msg[name] = value
    msg.set_content(mail.text)
    msg.add_alternative(mail.html, subtype="html")
    with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=10) as smtp:
        if s.SMTP_USE_TLS:
            smtp.starttls(context=ssl.create_default_context())
        if s.SMTP_USER:
            smtp.login(s.SMTP_USER, s.SMTP_PASSWORD)
        smtp.send_message(msg)


class EmailSender(Protocol):
    def send(self, to: str, template: str, locale: str, context: dict[str, str]) -> None: ...


class SmtpEmailSender:
    """Immediate delivery for transactional mail sent during a request."""

    def send(self, to: str, template: str, locale: str, context: dict[str, str]) -> None:
        mail = render(template, locale, context)
        mail.to = to
        try:
            smtp_transport(mail)
        except (OSError, smtplib.SMTPException):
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
