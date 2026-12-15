import redis as redis_lib

from app.core.redis import get_redis


def test_health_reports_dependencies(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


def test_health_degraded_when_redis_down(app, client):
    dead = redis_lib.Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    app.dependency_overrides[get_redis] = lambda: dead
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["redis"] == "error"
    assert response.json()["status"] == "degraded"


def test_security_headers_present(client):
    response = client.get("/api/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
