"""TOTP (RFC 6238) for administrators. Secrets are stored encrypted with a key derived from
SECRET_KEY, so a database dump alone does not reveal them."""

import base64
import hashlib

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_settings

ISSUER = "JobOrbit AI"


def _fernet() -> Fernet:
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"joborbit-admin-mfa").derive(
        get_settings().SECRET_KEY.encode()
    )
    return Fernet(base64.urlsafe_b64encode(key))


def new_secret() -> str:
    return pyotp.random_base32()


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(token: str) -> str | None:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return None


def provisioning_uri(email: str, secret: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER)


def matching_step(secret: str, code: str) -> int | None:
    """The time step a code belongs to (current ±1), or None. The caller refuses a step that was
    already used, so a code cannot be replayed."""
    if not code.isdigit() or len(code) != 6:
        return None
    totp = pyotp.TOTP(secret)
    now = totp.timecode(__import__("datetime").datetime.now())
    for step in (now - 1, now, now + 1):
        if pyotp.utils.strings_equal(totp.generate_otp(step), code):
            return step
    return None


def code_fingerprint(user_id, step: int) -> str:
    return hashlib.sha256(f"{user_id}:{step}".encode()).hexdigest()[:32]
