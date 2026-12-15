import redis
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.redis import get_redis

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db), r: redis.Redis = Depends(get_redis)) -> JSONResponse:
    result = {"status": "ok", "database": "ok", "redis": "ok"}
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        result["database"] = "error"
    try:
        r.ping()
    except Exception:
        result["redis"] = "error"
    if "error" in result.values():
        result["status"] = "degraded"
        return JSONResponse(result, status_code=503)
    return JSONResponse(result)
