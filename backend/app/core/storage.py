"""Where uploaded files live. Development and tests use local folders (MEDIA_ROOT, RESUME_ROOT);
production on serverless hosting uses one private S3-compatible bucket (Neon object storage),
with the areas kept apart by key prefix ("media/", "resumes/"). Nothing here makes an object
public: images and resumes are served only through the API."""

import os
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings

AREAS = ("media", "resumes")


class LocalStore:
    def __init__(self, roots: dict[str, Path]):
        self.roots = {area: Path(root) for area, root in roots.items()}

    def _path(self, area: str, key: str) -> Path:
        root = self.roots[area]
        root.mkdir(parents=True, exist_ok=True, mode=0o700 if area == "resumes" else 0o755)
        return root / key

    def put(self, area: str, key: str, data: bytes, content_type: str) -> None:
        fd = os.open(self._path(area, key), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)

    def get(self, area: str, key: str) -> bytes | None:
        path = self.roots[area] / key
        return path.read_bytes() if path.is_file() else None

    def delete(self, area: str, key: str) -> None:
        (self.roots[area] / key).unlink(missing_ok=True)

    def total_bytes(self, area: str, cap: int = 200_000) -> int | None:
        root = self.roots[area]
        if not root.is_dir():
            return None
        total = 0
        for i, path in enumerate(root.rglob("*")):
            if i >= cap:
                break
            if path.is_file():
                total += path.stat().st_size
        return total


class S3Store:
    def __init__(self, bucket: str, client):
        self.bucket, self.client = bucket, client

    def put(self, area: str, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=f"{area}/{key}", Body=data, ContentType=content_type
        )

    def get(self, area: str, key: str) -> bytes | None:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=f"{area}/{key}")
        except self.client.exceptions.NoSuchKey:
            return None
        return response["Body"].read()

    def delete(self, area: str, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=f"{area}/{key}")

    def total_bytes(self, area: str, cap: int = 200_000) -> int | None:
        total, seen = 0, 0
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=f"{area}/"
        )
        for page in pages:
            for obj in page.get("Contents", []):
                total += obj["Size"]
                seen += 1
                if seen >= cap:
                    return total
        return total


def _s3_client():
    """A boto3 client configured from the standard AWS_* variables Neon provides
    (AWS_ENDPOINT_URL_S3, AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY)."""
    import boto3

    return boto3.client("s3")


@lru_cache
def get_store() -> LocalStore | S3Store:
    settings = get_settings()
    if settings.STORAGE_BACKEND == "s3":
        if not settings.S3_BUCKET:
            raise RuntimeError("STORAGE_BACKEND=s3 needs S3_BUCKET.")
        return S3Store(settings.S3_BUCKET, _s3_client())
    return LocalStore({"media": settings.MEDIA_ROOT, "resumes": settings.RESUME_ROOT})
