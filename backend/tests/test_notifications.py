import smtplib
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import (
    AuditLog,
    EmailDeliveryLog,
    EmailNotification,
    EmailSuppression,
    JobAlert,
    NotificationPreference,
    User,
)
from app.notifications.queue import enqueue
from app.notifications.sender import send_due
from app.notifications.tokens import make_token, read_token
from tests.helpers import login, prime_csrf, register, token_from, verified_user


def user(db, email="u@example.com", verified=True):
    u = User(email=email, password_hash="x", full_name="Ana Lima", preferred_locale="pt")
    if verified:
        u.email_verified_at = datetime.now(UTC)
    db.add(u)
    db.flush()
    return u


def digest(db, u, key="digest:1", **kw):
    return enqueue(
        db,
        user=u,
        kind="digest_weekly",
        dedupe_key=key,
        context={"count": "1", "jobs": [], "link": "https://x.test/r"},
        scope="digest",
        **kw,
    )


class Transport:
    def __init__(self, error=None):
        self.error = error
        self.sent = []

    def __call__(self, mail):
        if self.error:
            raise self.error
        self.sent.append(mail)


# -- queue rules ----------------------------------------------------------------------------


def test_dedupe_key_queues_once(db):
    u = user(db)
    assert digest(db, u) is not None
    assert digest(db, u) is None
    assert db.query(EmailNotification).count() == 1


def test_daily_cap_of_four(db):
    u = user(db)
    for i in range(4):
        assert digest(db, u, key=f"d{i}").status == "queued"
    fifth = digest(db, u, key="d5")
    assert fifth is None
    assert (
        db.scalar(select(EmailNotification.status).where(EmailNotification.dedupe_key == "d5"))
        == "skipped"
    )


def test_unverified_gets_only_transactional(db):
    u = user(db, verified=False)
    assert digest(db, u) is None
    reset = enqueue(
        db,
        user=u,
        kind="reset_password",
        dedupe_key="r1",
        context={"link": "https://x"},
        transactional=True,
    )
    assert reset.status == "queued"


def test_suppressed_address(db):
    u = user(db)
    db.add(EmailSuppression(email=u.email, reason="550 mailbox unavailable"))
    db.flush()
    assert digest(db, u) is None
    assert db.scalar(select(EmailNotification.status)) == "suppressed"
    reset = enqueue(
        db,
        user=u,
        kind="reset_password",
        dedupe_key="r1",
        context={"link": "https://x"},
        transactional=True,
    )
    assert reset.status == "queued"


# -- delivery -------------------------------------------------------------------------------


def test_send_marks_sent_logs_and_sets_headers(db):
    u = user(db)
    digest(db, u)
    enqueue(
        db,
        user=u,
        kind="welcome",
        dedupe_key="w1",
        context={"link": "https://x.test"},
        transactional=True,
    )
    t = Transport()
    assert send_due(db, transport=t) == 2
    by_subject = {m.subject: m for m in t.sent}
    weekly = next(m for m in t.sent if "List-Unsubscribe" in m.headers)
    assert weekly.headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert "/api/email/unsubscribe?token=" in weekly.headers["List-Unsubscribe"]
    welcome = next(
        m for s, m in by_subject.items() if "JobOrbit" in s and "List-Unsubscribe" not in m.headers
    )
    assert welcome.to == u.email
    assert all(n.status == "sent" and n.sent_at for n in db.query(EmailNotification))
    assert db.query(EmailDeliveryLog).count() == 2
    assert send_due(db, transport=t) == 0  # nothing left


def test_permanent_rejection_suppresses(db):
    u = user(db)
    digest(db, u)
    refused = smtplib.SMTPRecipientsRefused({u.email: (550, b"5.1.1 No such user")})
    send_due(db, transport=Transport(refused))
    note = db.query(EmailNotification).one()
    assert note.status == "failed" and "550" in note.last_error
    assert db.scalar(select(EmailSuppression.email)) == u.email
    assert db.query(EmailDeliveryLog).one().smtp_code == 550


def test_temporary_failure_retries_then_fails(db):
    u = user(db)
    digest(db, u)
    busy = smtplib.SMTPResponseException(451, b"4.3.0 Try later")
    now = datetime.now(UTC)
    for minutes in (0, 2, 8, 40):
        send_due(db, transport=Transport(busy), now=now + timedelta(minutes=minutes))
    note = db.query(EmailNotification).one()
    assert note.attempts == 4 and note.status == "failed"
    assert db.query(EmailSuppression).count() == 0


def test_retry_waits_for_its_time(db):
    u = user(db)
    digest(db, u)
    now = datetime.now(UTC)
    send_due(db, transport=Transport(OSError("down")), now=now)
    t = Transport()
    assert send_due(db, transport=t, now=now + timedelta(seconds=10)) == 0
    assert send_due(db, transport=t, now=now + timedelta(minutes=2)) == 1
    assert db.query(EmailNotification).one().status == "sent"


def test_suppressed_after_queueing_is_not_sent(db):
    u = user(db)
    digest(db, u)
    db.add(EmailSuppression(email=u.email, reason="550"))
    db.flush()
    t = Transport()
    send_due(db, transport=t)
    assert t.sent == [] and db.query(EmailNotification).one().status == "suppressed"


# -- unsubscribe ----------------------------------------------------------------------------


def test_token_round_trip_and_tamper():
    import uuid

    uid = uuid.uuid4()
    token = make_token(uid, "job_alert", "abc")
    assert read_token(token) == (uid, "job_alert", "abc")
    with pytest.raises(ValueError):
        read_token(token[:-2] + ("aa" if not token.endswith("aa") else "bb"))
    with pytest.raises(ValueError):
        read_token("garbage")


def test_one_click_unsubscribe_turns_alert_off(client, db):
    u = user(db)
    alert = JobAlert(user_id=u.id, name="Python", query={}, frequency="instant")
    db.add(alert)
    db.flush()
    token = make_token(u.id, "job_alert", str(alert.id))
    r = client.post(f"/api/email/unsubscribe?token={token}", data={"List-Unsubscribe": "One-Click"})
    assert r.status_code == 200 and r.json()["kind"] == "job_alert"
    db.refresh(alert)
    assert alert.frequency == "off"
    assert client.post("/api/email/unsubscribe", data={"token": token}).status_code == 200


def test_token_cannot_touch_another_users_alert(client, db):
    a, b = user(db, "a@example.com"), user(db, "b@example.com")
    alert = JobAlert(user_id=a.id, name="Python", query={}, frequency="daily")
    db.add(alert)
    db.flush()
    forged = make_token(b.id, "job_alert", str(alert.id))
    assert client.post("/api/email/unsubscribe", data={"token": forged}).status_code == 404
    db.refresh(alert)
    assert alert.frequency == "daily"


def test_digest_unsubscribe_and_preview(client, db):
    u = user(db)
    db.add(NotificationPreference(user_id=u.id, digest="weekly", reminders=True))
    db.flush()
    token = make_token(u.id, "digest_weekly", "digest")
    preview = client.get("/api/email/unsubscribe", params={"token": token})
    assert preview.json() == {"kind": "digest_weekly", "scope": "digest", "valid": True}
    assert db.get(NotificationPreference, u.id).digest == "weekly"
    client.post("/api/email/unsubscribe", data={"token": token})
    prefs = db.get(NotificationPreference, u.id)
    db.refresh(prefs)
    assert prefs.digest == "off" and prefs.reminders is True
    bad = client.post("/api/email/unsubscribe", data={"token": token + "x"})
    assert bad.status_code == 400


# -- producers in the auth and admin flows ---------------------------------------------------


def test_welcome_is_queued_on_verification(client, outbox, db):
    assert register(client, email="new@example.com").status_code == 201
    token = token_from(outbox.last(to="new@example.com"))
    client.post("/api/auth/verify-email", json={"token": token})
    note = db.scalar(select(EmailNotification).where(EmailNotification.kind == "welcome"))
    assert note.email == "new@example.com" and note.transactional is True


def test_admin_verification_emails_employers(client, outbox, db):
    from app.cli import create_admin
    from tests.test_employer import ACME

    verified_user(client, outbox, email="boss@example.com", role="employer")
    from app.models import Company

    slug = client.put("/api/employer/profile", json=ACME).json()["company"]["slug"]
    company_id = db.scalar(select(Company.id).where(Company.slug == slug))
    client.post("/api/auth/logout")
    create_admin(db, email="root@example.com", full_name="Root", password="obsidian-lantern-93")
    db.flush()
    login(client, email="root@example.com", password="obsidian-lantern-93")
    prime_csrf(client)
    r = client.patch(
        f"/api/admin/companies/{company_id}/verification",
        json={"status": "rejected", "note": "Website does not match"},
    )
    assert r.status_code == 200 and r.json()["verification_status"] == "rejected"
    note = db.scalar(select(EmailNotification).where(EmailNotification.kind == "company_rejected"))
    assert note.email == "boss@example.com" and note.context["note"] == "Website does not match"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "company.verification"))


def test_non_admin_cannot_verify(client, outbox):
    verified_user(client, outbox, email="boss@example.com", role="employer")
    import uuid

    r = client.patch(
        f"/api/admin/companies/{uuid.uuid4()}/verification", json={"status": "verified"}
    )
    assert r.status_code == 403


def test_one_bad_email_does_not_resend_the_batch(db):
    """A send that raises something unexpected fails that email only; the ones already sent
    stay sent instead of rolling back and going out again on the next run."""
    a, b = user(db, "a@example.com"), user(db, "b@example.com")
    digest(db, a, key="d-a")
    digest(db, b, key="d-b")
    sent = []

    def transport(mail):
        if mail.to == "b@example.com":
            raise ValueError("Header values may not contain linefeed or carriage return characters")
        sent.append(mail.to)

    send_due(db, transport=transport)
    statuses = {n.email: n.status for n in db.query(EmailNotification)}
    assert statuses == {"a@example.com": "sent", "b@example.com": "failed"}
    send_due(db, transport=transport)
    assert sent == ["a@example.com"]


def test_subject_line_breaks_are_removed():
    from app.core.email import render

    mail = render(
        "job_alert",
        "en",
        {"alert": "Jobs\r\nBcc: x@evil.test", "count": "1", "jobs": [], "link": "https://x"},
    )
    assert "\n" not in mail.subject and "\r" not in mail.subject


def test_sends_through_real_smtp_transport(db, monkeypatch):
    """The real transport, against a stand-in SMTP server."""
    import smtplib

    from app.core.email import smtp_transport

    delivered = []

    class FakeSMTP:
        def __init__(self, *a, **k): ...
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, **k): ...
        def login(self, *a): ...
        def send_message(self, msg):
            delivered.append(msg)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    u = user(db)
    enqueue(
        db,
        user=u,
        kind="job_alert",
        dedupe_key="j1",
        scope="x",
        context={"alert": "Bad\nName", "count": "1", "jobs": [], "link": "https://x"},
    )
    assert send_due(db, transport=smtp_transport) == 1
    assert "\n" not in delivered[0]["Subject"]
