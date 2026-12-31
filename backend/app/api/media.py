from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.services.uploads import read_media

router = APIRouter(tags=["media"])


@router.get("/media/{key}")
def get_media(key: str) -> Response:
    data = read_media(key)
    if data is None:
        raise HTTPException(404)
    return Response(
        data,
        media_type="image/webp",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
