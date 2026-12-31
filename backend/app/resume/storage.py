"""Private resume storage (app.core.storage, area "resumes"). Never served by /api/media."""

import re
import secrets
from pathlib import Path

from app.core import storage
from app.core.config import get_settings

RESUME_KEY = re.compile(r"^[0-9a-f]{32}\.(pdf|docx)$")
MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def resume_root() -> Path:
    """The local folder (development and tests)."""
    root = Path(get_settings().RESUME_ROOT)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def store_resume(data: bytes, kind: str) -> str:
    key = f"{secrets.token_hex(16)}.{kind}"
    storage.get_store().put("resumes", key, data, MIME[kind])
    return key


def read_resume(key: str) -> bytes | None:
    return storage.get_store().get("resumes", key) if RESUME_KEY.match(key) else None


def delete_resume_file(key: str | None) -> None:
    if key and RESUME_KEY.match(key):
        storage.get_store().delete("resumes", key)
