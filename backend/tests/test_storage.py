"""File storage: local folders in development, an S3-compatible bucket (Neon) in production."""

import io

import pytest

from app.core import storage
from app.core.config import get_settings


class FakeS3:
    """Stands in for a boto3 S3 client: put/get/delete/list_objects_v2."""

    class exceptions:  # noqa: N801 - mirrors boto3's attribute
        class NoSuchKey(Exception):
            pass

    def __init__(self):
        self.objects: dict[tuple[str, str], bytes] = {}
        self.puts: list[dict] = []

    def put_object(self, Bucket, Key, Body, ContentType, **kw):  # noqa: N803
        self.puts.append({"Bucket": Bucket, "Key": Key, "ContentType": ContentType, **kw})
        self.objects[(Bucket, Key)] = Body

    def get_object(self, Bucket, Key):  # noqa: N803
        if (Bucket, Key) not in self.objects:
            raise self.exceptions.NoSuchKey()
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def delete_object(self, Bucket, Key):  # noqa: N803
        self.objects.pop((Bucket, Key), None)

    def get_paginator(self, name):
        objects = self.objects

        class Pages:
            def paginate(self, Bucket, Prefix):  # noqa: N803
                yield {
                    "Contents": [
                        {"Key": k, "Size": len(v)}
                        for (b, k), v in objects.items()
                        if b == Bucket and k.startswith(Prefix)
                    ]
                }

        return Pages()


def test_local_store_round_trip(tmp_path):
    store = storage.LocalStore({"media": tmp_path / "m", "resumes": tmp_path / "r"})
    store.put("resumes", "a.pdf", b"%PDF-1", "application/pdf")
    assert store.get("resumes", "a.pdf") == b"%PDF-1"
    assert store.total_bytes("resumes") == 6
    assert (tmp_path / "r" / "a.pdf").stat().st_mode & 0o777 == 0o600
    store.delete("resumes", "a.pdf")
    assert store.get("resumes", "a.pdf") is None
    assert store.total_bytes("media") is None  # folder not created yet


def test_s3_store_uses_prefixes_and_private_objects():
    fake = FakeS3()
    store = storage.S3Store("uploads", client=fake)
    store.put("media", "x.webp", b"img", "image/webp")
    store.put("resumes", "y.pdf", b"cv", "application/pdf")
    assert ("uploads", "media/x.webp") in fake.objects
    assert ("uploads", "resumes/y.pdf") in fake.objects
    assert all("ACL" not in p for p in fake.puts)  # the bucket stays private
    assert store.get("media", "x.webp") == b"img"
    assert store.get("media", "missing.webp") is None
    assert store.total_bytes("resumes") == 2
    store.delete("resumes", "y.pdf")
    assert store.get("resumes", "y.pdf") is None


def test_backend_is_chosen_by_settings(monkeypatch):
    monkeypatch.setattr(get_settings(), "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(get_settings(), "S3_BUCKET", "uploads")
    monkeypatch.setattr(storage, "_s3_client", lambda: FakeS3())
    storage.get_store.cache_clear()
    try:
        assert isinstance(storage.get_store(), storage.S3Store)
    finally:
        storage.get_store.cache_clear()
    monkeypatch.setattr(get_settings(), "STORAGE_BACKEND", "local")
    assert isinstance(storage.get_store(), storage.LocalStore)
    storage.get_store.cache_clear()


def test_s3_backend_needs_a_bucket(monkeypatch):
    monkeypatch.setattr(get_settings(), "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(get_settings(), "S3_BUCKET", "")
    storage.get_store.cache_clear()
    with pytest.raises(RuntimeError, match="S3_BUCKET"):
        storage.get_store()
    storage.get_store.cache_clear()


def test_media_and_resumes_go_through_the_store(client, monkeypatch):
    """Uploads, the media route and resume downloads all use the configured store."""
    fake = FakeS3()
    monkeypatch.setattr(storage, "get_store", lambda: storage.S3Store("uploads", client=fake))
    from app.resume.storage import delete_resume_file, read_resume, store_resume
    from app.services.uploads import read_media

    key = store_resume(b"%PDF-1.4 test", "pdf")
    assert ("uploads", f"resumes/{key}") in fake.objects
    assert read_resume(key) == b"%PDF-1.4 test"
    assert read_resume("../../etc/passwd") is None
    delete_resume_file(key)
    assert read_resume(key) is None

    fake.objects[("uploads", "media/" + "a" * 32 + ".webp")] = b"RIFF"
    assert read_media("a" * 32 + ".webp") == b"RIFF"
    r = client.get("/api/media/" + "a" * 32 + ".webp")
    assert (
        r.status_code == 200 and r.content == b"RIFF" and r.headers["content-type"] == "image/webp"
    )
    assert client.get("/api/media/" + "b" * 32 + ".webp").status_code == 404
