from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.services.uploads import MEDIA_KEY, media_root

router = APIRouter(tags=["media"])


@router.get("/media/{key}")
def get_media(key: str) -> FileResponse:
    if not MEDIA_KEY.match(key):
        raise HTTPException(404)
    path = media_root() / key
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(
        path,
        media_type="image/webp",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
