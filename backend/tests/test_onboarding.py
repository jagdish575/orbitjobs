from fastapi import APIRouter, Depends

from app.api.deps import require_roles
from tests.helpers import verified_user


def test_candidate_can_add_employer_role(client, outbox):
    verified_user(client, outbox)
    response = client.post("/api/me/roles", json={"role": "employer"})
    assert response.status_code == 200
    assert client.get("/api/me").json()["roles"] == ["candidate", "employer"]


def test_adding_existing_role_is_idempotent(client, outbox):
    verified_user(client, outbox)
    assert client.post("/api/me/roles", json={"role": "candidate"}).status_code == 200
    assert client.get("/api/me").json()["roles"] == ["candidate"]


def test_admin_role_cannot_be_self_assigned(client, outbox):
    verified_user(client, outbox)
    assert client.post("/api/me/roles", json={"role": "admin"}).status_code == 422
    assert client.post("/api/me/roles", json={"role": "super_admin"}).status_code == 422


def test_require_roles_blocks_non_admin(app, client, outbox):
    router = APIRouter()

    @router.get("/api/_test/admin-only")
    def admin_only(user=Depends(require_roles("admin"))):
        return {"ok": True}

    app.include_router(router)
    verified_user(client, outbox)
    assert client.get("/api/_test/admin-only").status_code == 403


def test_unverified_user_cannot_add_role(client, outbox):
    from tests.helpers import login, register

    register(client)
    login(client)
    assert client.post("/api/me/roles", json={"role": "employer"}).status_code == 403


def test_locale_update_validated_and_persisted(client, outbox):
    verified_user(client, outbox)
    assert client.patch("/api/me", json={"preferred_locale": "xx"}).status_code == 422
    assert client.patch("/api/me", json={"preferred_locale": "ar"}).status_code == 200
    assert client.get("/api/me").json()["preferred_locale"] == "ar"


def test_name_update(client, outbox):
    verified_user(client, outbox)
    assert client.patch("/api/me", json={"full_name": "  Jane   Q. Doe "}).status_code == 200
    assert client.get("/api/me").json()["full_name"] == "Jane Q. Doe"


def test_create_admin_cli(db, capsys):
    from app.cli import create_admin
    from app.models import User

    create_admin(db, email="Root@Example.com", full_name="Root", password="obsidian-lantern-93")
    user = db.query(User).filter_by(email="root@example.com").one()
    assert user.role_names == {"admin", "super_admin"}
    assert user.email_verified_at is not None
