"""Image uploads: verified by content, re-encoded, stored with a random key (app.core.storage)."""

import io
import re
import uuid
import warnings
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.core import storage
from app.core.config import get_settings

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_DIMENSION = 512
MEDIA_KEY = re.compile(r"^[0-9a-f]{32}\.webp$")
MAX_PIXELS = 16_000_000  # ~4000x4000; checked from the header before decoding
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

_SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")


def _looks_like_image(head: bytes) -> bool:
    if any(head.startswith(sig) for sig in _SIGNATURES):
        return True
    return head[:4] == b"RIFF" and head[8:12] == b"WEBP"


def _invalid() -> HTTPException:
    return HTTPException(
        422,
        detail={
            "code": "invalid_image",
            "message": "Upload a PNG, JPEG or WebP image up to 4000×4000 pixels.",
        },
    )


def media_root() -> Path:
    root = Path(get_settings().MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_image(upload: UploadFile) -> str:
    data = upload.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            413, detail={"code": "file_too_large", "message": "Images must be 2 MB or smaller."}
        )
    if not _looks_like_image(data[:16]):
        raise HTTPException(
            422, detail={"code": "invalid_image", "message": "Upload a PNG, JPEG or WebP image."}
        )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as probe:
                if probe.width * probe.height > MAX_PIXELS:
                    raise _invalid()
                probe.verify()
            with Image.open(io.BytesIO(data)) as img:
                img.draft("RGB", (MAX_DIMENSION, MAX_DIMENSION))  # JPEG: decode at reduced size
                img.thumbnail((MAX_DIMENSION, MAX_DIMENSION))  # shrink before any mode conversion
                img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
                out = io.BytesIO()
                img.save(out, "WEBP", quality=85)  # re-encoding drops metadata and payloads
    except HTTPException:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        SyntaxError,
        ValueError,
    ):
        raise _invalid() from None
    key = f"{uuid.uuid4().hex}.webp"
    storage.get_store().put("media", key, out.getvalue(), "image/webp")
    return key


def read_media(key: str) -> bytes | None:
    return storage.get_store().get("media", key) if MEDIA_KEY.match(key) else None


def delete_media(key: str | None) -> None:
    if key and MEDIA_KEY.match(key):
        storage.get_store().delete("media", key)


def media_url(key: str | None) -> str | None:
    return f"/api/media/{key}" if key else None
