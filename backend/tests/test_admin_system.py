"""Admin email views, the system page and the audit log."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.email import TEMPLATES
from app.core.locales import SUPPORTED_LOCALES
from app.models import AuditLog, EmailNotification, EmailSuppression
from tests.helpers import admin_login, verified_user
from tests.test_admin_users import user

PW = "obsidian-lantern-93"


@pytest.fixture
def mod(client, db):
    admin_login(client, db, "mod@example.com", PW, role="admin")
    return client


@pytest.fixture
def root(client, db):
    admin_login(client, db, "root@example.com", PW)
    return client


def actions(db, action):
    return db.scalars(select(AuditLog).where(AuditLog.action == action)).all()


def test_every_template_previews_in_every_locale(mod, redis_client):
    kinds = mod.get("/api/admin/email/templates").json()["items"]
    assert {k["kind"] for k in kinds} == set(TEMPLATES)
    for kind in TEMPLATES:
        # 13 kinds x 30 locales is more than the 300-a-minute admin limit; reset it per kind.
        for key in redis_client.scan_iter("*admin:*"):
            redis_client.delete(key)
        for locale in SUPPORTED_LOCALES:
            r = mod.get(f"/api/admin/email/templates/{kind}", params={"locale": locale})
            assert r.status_code == 200, (kind, locale)
            body = r.json()
            assert body["subject"] and body["html"] and body["text"]
            assert "<script>" not in body["html"]
    assert mod.get("/api/admin/email/templates/nope").status_code == 404
    assert mod.get("/api/admin/email/templates/welcome", params={"locale": "xx"}).status_code == 422


def test_notifications_and_suppressions(mod, db):
    db.add(
        EmailNotification(
            email="bounce@example.com",
            kind="job_alert",
            locale="en",
            context={},
            dedupe_key="n-1",
            status="failed",
            last_error="550 no such user",
            scheduled_for=datetime.now(UTC),
        )
    )
    s = EmailSuppression(email="bounce@example.com", reason="hard bounce")
    db.add(s)
    db.flush()
    listing = mod.get("/api/admin/email/notifications", params={"status": "failed"}).json()
    assert [n["email"] for n in listing["items"]] == ["bounce@example.com"]
    assert "context" not in listing["items"][0]
    found = mod.get("/api/admin/email/notifications", params={"email": "bounce"}).json()
    assert found["total"] == 1
    sup = mod.get("/api/admin/email/suppressions").json()["items"]
    assert [x["email"] for x in sup] == ["bounce@example.com"]
    assert mod.delete(f"/api/admin/email/suppressions/{s.id}").status_code == 204
    assert mod.get("/api/admin/email/suppressions").json()["items"] == []
    assert len(actions(db, "email.suppression_lift")) == 1
    assert mod.delete(f"/api/admin/email/suppressions/{s.id}").status_code == 404


def test_user_preferences_view_is_audited(mod, db):
    u = user(db)
    got = mod.get(f"/api/admin/email/users/{u.id}/preferences").json()
    assert got == {"digest": "off", "reminders": False, "alert_default": "daily"}
    assert len(actions(db, "email.preferences_view")) == 1
    put = mod.put(f"/api/admin/email/users/{u.id}/preferences", json={"digest": "weekly"})
    assert put.status_code == 200 and put.json()["digest"] == "weekly"
    assert len(actions(db, "email.preferences_update")) == 1
    assert (
        mod.put(f"/api/admin/email/users/{u.id}/preferences", json={"digest": "x"}).status_code
        == 422
    )


def test_system_needs_super_admin(mod):
    assert mod.get("/api/admin/system").status_code == 403


def test_system_reports_clamav_down_not_an_error(root, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "CLAMAV_HOST", "127.0.0.1")
    monkeypatch.setattr(settings, "CLAMAV_PORT", 1)  # nothing listens here
    r = root.get("/api/admin/system")
    assert r.status_code == 200
    body = r.json()
    assert body["clamav"]["status"] == "down"
    assert body["database"]["status"] == "ok" and body["database"]["size_bytes"] > 0
    assert body["redis"]["status"] == "ok"
    assert body["worker"]["status"] in ("ok", "stale", "missing")
    assert {"media_bytes", "resume_bytes"} <= set(body["storage"])
    assert "password" not in str(body["smtp"]).lower() or body["smtp"].get("password") is None
    assert "SMTP_PASSWORD" not in str(body)
    assert isinstance(body["recent_errors"], dict)


def test_system_reports_clamav_off_when_not_configured(root, monkeypatch):
    monkeypatch.setattr(get_settings(), "CLAMAV_HOST", "")
    assert root.get("/api/admin/system").json()["clamav"]["status"] == "off"


def test_audit_filters(mod, db):
    u = user(db)
    mod.get(f"/api/admin/users/{u.id}")
    old = AuditLog(action="user.suspend", target_type="user", target_id=str(u.id), details={})
    db.add(old)
    db.flush()
    old.created_at = datetime.now(UTC) - timedelta(days=10)
    db.flush()
    all_rows = mod.get("/api/admin/audit").json()
    assert all_rows["total"] >= 3
    by_action = mod.get("/api/admin/audit", params={"action": "user.view"}).json()
    assert by_action["total"] == 1 and by_action["items"][0]["actor_email"] == "mod@example.com"
    by_target = mod.get("/api/admin/audit", params={"target_id": str(u.id)}).json()
    assert by_target["total"] == 2
    recent = mod.get(
        "/api/admin/audit",
        params={
            "target_id": str(u.id),
            "from": (datetime.now(UTC) - timedelta(days=1)).date().isoformat(),
        },
    ).json()
    assert recent["total"] == 1
    by_actor = mod.get("/api/admin/audit", params={"actor": "mod@example.com"}).json()
    assert by_actor["total"] >= 2 and all(
        i["actor_email"] == "mod@example.com" for i in by_actor["items"]
    )


def test_candidates_cannot_see_email_admin(client, outbox):
    verified_user(client, outbox)
    assert client.get("/api/admin/email/notifications").status_code == 403
    assert client.get("/api/admin/audit").status_code == 403
