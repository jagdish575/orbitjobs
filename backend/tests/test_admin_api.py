from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.api import admin as admin_api
from app.cli import create_admin
from app.models import AgentConfiguration, AiUsage, AuditLog
from tests.helpers import login, prime_csrf, verified_user

ADMIN_PW = "obsidian-lantern-93"


@pytest.fixture
def queued(monkeypatch):
    calls = []
    monkeypatch.setattr(admin_api, "enqueue", lambda name, **kw: calls.append((name, kw)))
    return calls


@pytest.fixture
def admin_client(client, db):
    create_admin(db, email="root@example.com", full_name="Root", password=ADMIN_PW)
    db.flush()
    assert login(client, email="root@example.com", password=ADMIN_PW).status_code == 200
    prime_csrf(client)
    return client


ROUTES = [
    ("get", "/api/admin/agent"),
    ("post", "/api/admin/agent/pause"),
    ("patch", "/api/admin/agent"),
    ("post", "/api/admin/agent/run"),
    ("get", "/api/admin/sources"),
    ("get", "/api/admin/runs"),
    ("get", "/api/admin/records"),
    ("get", "/api/admin/ai"),
    ("get", "/api/admin/reports/daily"),
]


@pytest.mark.parametrize("method,path", ROUTES)
def test_candidates_are_forbidden(client, outbox, method, path):
    verified_user(client, outbox)
    response = getattr(client, method)(path, **({"json": {}} if method != "get" else {}))
    assert response.status_code == 403


def test_anonymous_is_unauthenticated(client):
    assert client.get("/api/admin/agent").status_code == 401


def test_pause_resume_stop_start_audited(admin_client, db, queued, redis_client):
    assert admin_client.post("/api/admin/agent/pause").json()["config"]["state"] == "paused"
    assert admin_client.post("/api/admin/agent/resume").json()["config"]["state"] == "running"
    assert admin_client.post("/api/admin/agent/stop").json()["config"]["state"] == "stopped"
    assert redis_client.exists("agent:cancel")
    assert admin_client.post("/api/admin/agent/start").json()["config"]["state"] == "running"
    actions = set(db.scalars(select(AuditLog.action).where(AuditLog.action.like("agent.%"))))
    assert {"agent.pause", "agent.resume", "agent.stop", "agent.start"} <= actions


def test_patch_settings_validated(admin_client, db):
    assert admin_client.patch("/api/admin/agent", json={"daily_target": 0}).status_code == 422
    assert (
        admin_client.patch("/api/admin/agent", json={"discovery_interval_minutes": 5}).status_code
        == 422
    )
    ok = admin_client.patch(
        "/api/admin/agent", json={"daily_target": 75, "ai_daily_token_budget": 5000}
    )
    assert ok.status_code == 200 and ok.json()["config"]["daily_target"] == 75
    assert db.get(AgentConfiguration, 1).daily_target == 75


def test_run_and_maintenance_actions_enqueue(admin_client, queued):
    assert admin_client.post("/api/admin/agent/run", json={}).status_code == 202
    for path in ("retry-failed", "verify", "dedup"):
        assert admin_client.post(f"/api/admin/agent/{path}").status_code == 202
    assert (
        admin_client.post("/api/admin/agent/reprocess", json={"status": "rejected"}).status_code
        == 202
    )
    names = [name for name, _ in queued]
    assert names[0] == "workers.tasks.run_discovery_task" and "workers.tasks.verify_task" in names


def test_sources_crud_and_identifier_validation(admin_client, db, queued):
    created = admin_client.post(
        "/api/admin/sources", json={"kind": "lever", "identifier": "acme", "company_name": "Acme"}
    )
    assert created.status_code == 201 and created.json()["enabled"] is False
    for bad in ("../../etc", "acme?x=1", "a/b", "", "x" * 201):
        r = admin_client.post(
            "/api/admin/sources", json={"kind": "lever", "identifier": bad, "company_name": "A"}
        )
        assert r.status_code == 422, bad
    dup = admin_client.post(
        "/api/admin/sources", json={"kind": "lever", "identifier": "acme", "company_name": "A"}
    )
    assert dup.status_code == 409
    sid = created.json()["id"]
    patched = admin_client.patch(f"/api/admin/sources/{sid}", json={"enabled": True, "priority": 5})
    assert patched.json()["enabled"] is True and patched.json()["priority"] == 5
    listing = admin_client.get("/api/admin/sources", params={"enabled": "true"}).json()
    assert listing["total"] == 1 and listing["items"][0]["identifier"] == "acme"
    assert admin_client.post(f"/api/admin/sources/{sid}/run").status_code == 202
    assert queued[-1][1] == {"trigger": "single_source", "source_id": sid, "force": True}


def test_remoteok_cannot_run_until_listings_show_attribution(admin_client, db, queued):
    created = admin_client.post(
        "/api/admin/sources",
        json={"kind": "remoteok", "identifier": "remoteok", "company_name": "Remote OK"},
    )
    assert created.status_code == 201
    sid = created.json()["id"]
    enable = admin_client.patch(f"/api/admin/sources/{sid}", json={"enabled": True})
    assert enable.status_code == 409
    assert enable.json()["detail"]["code"] == "attribution_unsupported"
    assert admin_client.post(f"/api/admin/sources/{sid}/run").status_code == 409
    assert not queued
    assert admin_client.get("/api/admin/sources").json()["items"][0]["enabled"] is False


def test_ai_endpoint_masks_key_and_reports_auth_failure(admin_client, db):
    db.add(
        AiUsage(
            provider="euri", model="m", operation="job_facts", status="disabled", latency_ms=120
        )
    )
    db.flush()
    body = admin_client.get("/api/admin/ai").json()
    assert body["api_key"] in ("set", "not set")
    assert "euri-" not in str(body)
    assert body["today"]["requests"] == 1 and body["today"]["errors"] == 1
    assert body["status"] in ("auth_failed", "not_configured")


def test_runs_records_and_report(admin_client, db):
    assert admin_client.get("/api/admin/runs").json() == {
        "items": [],
        "total": 0,
        "page": 1,
        "page_size": 25,
    }
    assert admin_client.get("/api/admin/records", params={"status": "failed"}).json()["total"] == 0
    report = admin_client.get(
        "/api/admin/reports/daily", params={"date": datetime.now(UTC).date().isoformat()}
    )
    assert report.status_code == 200 and report.json()["target"] == 50
    assert (
        admin_client.get("/api/admin/runs/00000000-0000-0000-0000-000000000000").status_code == 404
    )


def test_records_rejects_unknown_status(admin_client):
    assert admin_client.get("/api/admin/records", params={"status": "bogus"}).status_code == 422
    assert admin_client.get("/api/admin/records", params={"status": "failed"}).status_code == 200


def test_sources_rejects_unknown_kind(admin_client):
    assert admin_client.get("/api/admin/sources", params={"kind": "bogus"}).status_code == 422
    assert admin_client.get("/api/admin/sources", params={"kind": "lever"}).status_code == 200


def test_source_patch_refuses_settings_that_do_nothing(admin_client):
    sid = admin_client.post(
        "/api/admin/sources", json={"kind": "lever", "identifier": "pace", "company_name": "P"}
    ).json()["id"]
    # pacing is per host for every source (agents.net.PacedFetch), not a per-source setting
    r = admin_client.patch(f"/api/admin/sources/{sid}", json={"min_interval_s": 30})
    assert r.status_code == 422


@pytest.mark.parametrize("state", ["paused", "stopped"])
def test_manual_runs_are_refused_while_the_agent_is_not_running(admin_client, db, queued, state):
    sid = admin_client.post(
        "/api/admin/sources", json={"kind": "lever", "identifier": "idle", "company_name": "I"}
    ).json()["id"]
    action = {"paused": "pause", "stopped": "stop"}[state]
    assert admin_client.post(f"/api/admin/agent/{action}").status_code == 200
    for path in ("/api/admin/agent/run", f"/api/admin/sources/{sid}/run"):
        r = admin_client.post(path, json={})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "agent_not_running", path
    assert not queued
