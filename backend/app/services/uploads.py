"""Image uploads: verified by content, re-encoded, stored under MEDIA_ROOT with a random key."""

import io
import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_DIMENSION = 512
MEDIA_KEY = re.compile(r"^[0-9a-f]{32}\.webp$")
Image.MAX_IMAGE_PIXELS = 40_000_000

_SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")


def _looks_like_image(head: bytes) -> bool:
    if any(head.startswith(sig) for sig in _SIGNATURES):
        return True
    return head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def media_root() -> Path:
    root = Path(get_settings().MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_image(upload: UploadFile) -> str:
    data = upload.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, detail={"code": "file_too_large",
                                         "message": "Images must be 2 MB or smaller."})
    if not _looks_like_image(data[:16]):
        raise HTTPException(422, detail={"code": "invalid_image",
                                         "message": "Upload a PNG, JPEG or WebP image."})
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(data)) as img:
            img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
            img.thumbnail((MAX_DIMENSION, MAX_DIMENSION))
            out = io.BytesIO()
            img.save(out, "WEBP", quality=85)  # re-encoding drops metadata and payloads
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(422, detail={"code": "invalid_image",
                                         "message": "Upload a PNG, JPEG or WebP image."}) from None
    key = f"{uuid.uuid4().hex}.webp"
    (media_root() / key).write_bytes(out.getvalue())
    return key


def delete_media(key: str | None) -> None:
    if key and MEDIA_KEY.match(key):
        (media_root() / key).unlink(missing_ok=True)


def media_url(key: str | None) -> str | None:
    return f"/api/media/{key}" if key else None
