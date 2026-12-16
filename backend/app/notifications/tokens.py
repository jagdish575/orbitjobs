"""Unsubscribe tokens: the user, the kind of email and what it applies to (an alert id, or the
digest), signed with SECRET_KEY. They don't expire: an old email's link must keep working."""

import base64
import hashlib
import hmac
import uuid

from app.core.config import get_settings


def _sign(payload: bytes) -> str:
    key = get_settings().SECRET_KEY.encode()
    return hmac.new(key, b"unsubscribe:" + payload, hashlib.sha256).hexdigest()[:32]


def make_token(user_id: uuid.UUID, kind: str, scope: str = "") -> str:
    payload = f"v1|{user_id}|{kind}|{scope}".encode()
    return f"{base64.urlsafe_b64encode(payload).decode().rstrip('=')}.{_sign(payload)}"


def read_token(token: str) -> tuple[uuid.UUID, str, str]:
    try:
        body, signature = token.split(".", 1)
        payload = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
    except (ValueError, TypeError):
        raise ValueError("malformed token") from None
    if not hmac.compare_digest(signature, _sign(payload)):
        raise ValueError("bad signature")
    try:
        version, user_id, kind, scope = payload.decode().split("|", 3)
        if version != "v1":
            raise ValueError("unknown version")
        return uuid.UUID(user_id), kind, scope
    except (ValueError, UnicodeDecodeError):
        raise ValueError("malformed token") from None
