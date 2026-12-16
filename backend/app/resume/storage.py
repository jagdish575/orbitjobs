"""Private resume storage under RESUME_ROOT. Never served by /api/media."""

import os
import re
import secrets
from pathlib import Path

from app.core.config import get_settings

RESUME_KEY = re.compile(r"^[0-9a-f]{32}\.(pdf|docx)$")


def resume_root() -> Path:
    root = Path(get_settings().RESUME_ROOT)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def store_resume(data: bytes, kind: str) -> str:
    key = f"{secrets.token_hex(16)}.{kind}"
    path = resume_root() / key
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    return key


def resume_path(key: str) -> Path | None:
    return resume_root() / key if RESUME_KEY.match(key) else None


def delete_resume_file(key: str | None) -> None:
    if key and RESUME_KEY.match(key):
        (resume_root() / key).unlink(missing_ok=True)
