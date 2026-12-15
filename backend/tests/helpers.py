import re
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

STRONG_PW = "violet-orbit-tamarind-42"


def prime_csrf(client: TestClient) -> None:
    token = client.get("/api/auth/csrf").json()["csrf_token"]
    client.headers["X-CSRF-Token"] = token


def register(
    client: TestClient,
    email: str = "jane@example.com",
    role: str = "candidate",
    password: str = STRONG_PW,
    full_name: str = "Jane Doe",
):
    prime_csrf(client)
    return client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "role": role,
            "locale": "en",
        },
    )


def token_from(mail) -> str:
    match = re.search(r"https?://\S+token=[\w\-]+", mail.text)
    assert match, mail.text
    return parse_qs(urlparse(match.group(0)).query)["token"][0]


def login(client: TestClient, email: str = "jane@example.com", password: str = STRONG_PW):
    prime_csrf(client)
    return client.post("/api/auth/login", json={"email": email, "password": password})


def verified_user(
    client: TestClient, outbox, email: str = "jane@example.com", role: str = "candidate"
) -> None:
    assert register(client, email=email, role=role).status_code == 201
    token = token_from(outbox.last(to=email))
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert login(client, email=email).status_code == 200
