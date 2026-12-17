import io
import logging

import pytest
from docx import Document

from ai_engine import FakeProvider
from app.api.resumes import get_resume_ai, get_resume_scanner
from app.resume.files import ResumeFileError
from app.resume.storage import resume_root
from tests.helpers import login, register, token_from, verified_user

MARKER = "ZQX-PRIVATE-MARKER-7731"


def resume_docx(extra_line: str = "") -> bytes:
    doc = Document()
    for line in [
        "Jane Doe",
        "Senior Python Developer",
        "Berlin, Germany",
        "jane.cv@example.com | +49 30 1234567",
        "Summary",
        f"Backend engineer. {MARKER}",
        "Experience",
        "Python Developer — Acme GmbH",
        "Jan 2020 – Present",
        "Skills",
        "Python, SQL, Docker",
        extra_line,
    ]:
        doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


class CleanScanner:
    def __init__(self):
        self.scanned = 0

    def scan(self, data):
        self.scanned += 1


class DownScanner:
    def scan(self, data):
        raise ResumeFileError("scan_unavailable")


@pytest.fixture
def scanner(app):
    s = CleanScanner()
    app.dependency_overrides[get_resume_scanner] = lambda: s
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider([])
    return s


def upload(client, data=None, name="cv.docx", use_ai=False):
    return client.post(
        "/api/candidate/resumes",
        files={"file": (name, data or resume_docx(), "application/octet-stream")},
        data={"use_ai": "true" if use_ai else "false"},
    )


def test_upload_returns_extraction_and_leaves_profile_alone(client, outbox, scanner):
    verified_user(client, outbox)
    before = client.get("/api/candidate/profile").json()
    r = upload(client)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["resume"]["scan_status"] == "clean" and body["resume"]["is_primary"] is True
    ex = body["extraction"]
    assert ex["fields"]["current_title"] == "Senior Python Developer"
    assert ex["fields"]["skills"][:3] == ["Python", "SQL", "Docker"]
    assert ex["sources"]["skills"] == "rules"
    assert ex["current"]["full_name"] == "Jane Doe" and ex["ai_used"] is False
    assert scanner.scanned == 1
    assert client.get("/api/candidate/profile").json() == before


def test_apply_changes_only_chosen_fields(client, outbox, scanner):
    verified_user(client, outbox)
    client.put("/api/candidate/profile", json={"summary": "Mine.", "skills": ["Go"]})
    rid = upload(client).json()["resume"]["id"]
    r = client.post(
        f"/api/candidate/resumes/{rid}/apply",
        json={
            "fields": {"current_title": "Senior Python Developer", "skills": ["Python", "SQL"]},
            "lists": {"skills": "add"},
        },
    )
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["current_title"] == "Senior Python Developer"
    assert p["summary"] == "Mine."  # not chosen, untouched
    assert p["skills"] == ["Go", "Python", "SQL"]
    ex = client.get(f"/api/candidate/resumes/{rid}/extraction").json()
    assert ex["status"] == "applied"


def test_apply_replace_list_and_validation(client, outbox, scanner):
    verified_user(client, outbox)
    client.put("/api/candidate/profile", json={"skills": ["Go", "Rust"]})
    rid = upload(client).json()["resume"]["id"]
    ok = client.post(
        f"/api/candidate/resumes/{rid}/apply",
        json={"fields": {"skills": ["Python"]}, "lists": {"skills": "replace"}},
    )
    assert ok.json()["skills"] == ["Python"]
    rid2 = upload(client).json()["resume"]["id"]
    bad = client.post(
        f"/api/candidate/resumes/{rid2}/apply",
        json={"fields": {"experience": [{"title": "", "company": "X"}]}, "lists": {}},
    )
    assert bad.status_code == 422
    unknown = client.post(
        f"/api/candidate/resumes/{rid2}/apply", json={"fields": {"is_admin": True}, "lists": {}}
    )
    assert unknown.status_code == 422


def test_full_name_can_be_applied(client, outbox, scanner):
    verified_user(client, outbox)
    rid = upload(client).json()["resume"]["id"]
    client.post(
        f"/api/candidate/resumes/{rid}/apply",
        json={"fields": {"full_name": "Jane Q. Doe"}, "lists": {}},
    )
    assert client.get("/api/me").json()["full_name"] == "Jane Q. Doe"


def test_sixth_resume_is_refused(client, outbox, scanner):
    verified_user(client, outbox)
    for _ in range(5):
        assert upload(client).status_code == 201
    r = upload(client)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "resume_limit"


def test_bad_files_get_codes_and_leave_nothing(client, outbox, scanner):
    verified_user(client, outbox)
    before = set(resume_root().iterdir())
    r = upload(client, b"\x89PNG\r\n\x1a\n" + b"0" * 50, name="cv.pdf")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "unsupported_type"
    assert client.get("/api/candidate/resumes").json() == []
    assert set(resume_root().iterdir()) == before


def test_scanner_down_stores_nothing(client, outbox, app):
    app.dependency_overrides[get_resume_scanner] = lambda: DownScanner()
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider([])
    verified_user(client, outbox)
    before = set(resume_root().iterdir())
    r = upload(client)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "scan_unavailable"
    assert client.get("/api/candidate/resumes").json() == []
    assert set(resume_root().iterdir()) == before


def test_scanner_not_configured_is_503(client, outbox, app):
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider([])
    verified_user(client, outbox)
    # no override: real get_resume_scanner with CLAMAV_HOST empty and scanning required
    r = upload(client)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "scan_unavailable"


def test_skipped_scan_is_labelled(client, outbox, app):
    app.dependency_overrides[get_resume_scanner] = lambda: None
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider([])
    verified_user(client, outbox)
    assert upload(client).json()["resume"]["scan_status"] == "skipped"


def test_other_users_resume_is_404_everywhere(client, outbox, scanner):
    verified_user(client, outbox)
    rid = upload(client).json()["resume"]["id"]
    client.post("/api/auth/logout")
    verified_user(client, outbox, email="other@example.com")
    for method, path in [
        ("get", f"/api/candidate/resumes/{rid}/file"),
        ("get", f"/api/candidate/resumes/{rid}/extraction"),
        ("patch", f"/api/candidate/resumes/{rid}"),
        ("delete", f"/api/candidate/resumes/{rid}"),
        ("post", f"/api/candidate/resumes/{rid}/apply"),
        ("post", f"/api/candidate/resumes/{rid}/discard"),
    ]:
        kwargs = {"json": {"fields": {}, "lists": {}}} if path.endswith("apply") else {}
        if method == "patch":
            kwargs = {"json": {"is_primary": True}}
        assert getattr(client, method)(path, **kwargs).status_code == 404, path


def test_download_is_an_attachment(client, outbox, scanner):
    verified_user(client, outbox)
    data = resume_docx()
    rid = upload(client, data).json()["resume"]["id"]
    r = client.get(f"/api/candidate/resumes/{rid}/file")
    assert r.status_code == 200 and r.content == data
    assert r.headers["content-disposition"].startswith("attachment")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_primary_and_delete(client, outbox, scanner):
    verified_user(client, outbox)
    first = upload(client).json()["resume"]
    second = upload(client).json()["resume"]
    assert second["is_primary"] is False
    client.patch(f"/api/candidate/resumes/{second['id']}", json={"is_primary": True})
    listed = {r["id"]: r["is_primary"] for r in client.get("/api/candidate/resumes").json()}
    assert listed == {first["id"]: False, second["id"]: True}
    files_before = len(list(resume_root().iterdir()))
    assert client.delete(f"/api/candidate/resumes/{second['id']}").status_code == 204
    assert len(list(resume_root().iterdir())) == files_before - 1
    remaining = client.get("/api/candidate/resumes").json()
    assert [r["is_primary"] for r in remaining] == [True]


def test_discard_wipes_text(client, outbox, scanner, db):
    from app.models import ResumeExtraction

    verified_user(client, outbox)
    rid = upload(client).json()["resume"]["id"]
    assert client.post(f"/api/candidate/resumes/{rid}/discard").status_code == 204
    ex = db.query(ResumeExtraction).one()
    db.refresh(ex)
    assert ex.status == "discarded" and ex.raw_text is None


def test_ai_fills_only_gaps_when_asked(client, outbox, app, scanner):
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider(
        [{"summary": "AI summary", "current_title": "AI title", "projects": [{"name": "Orbit"}]}]
    )
    verified_user(client, outbox)
    ex = upload(client, use_ai=True).json()["extraction"]
    assert ex["fields"]["current_title"] == "Senior Python Developer"  # rules found it
    assert ex["fields"]["projects"] == [{"name": "Orbit", "description": None, "url": None}]
    assert ex["sources"]["projects"] == "ai" and ex["ai_used"] is True


def test_ai_unavailable_is_reported(client, outbox, app, scanner):
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider([None])
    verified_user(client, outbox)
    ex = upload(client, use_ai=True).json()["extraction"]
    assert ex["ai_unavailable"] is True and ex["ai_used"] is False


def test_resume_text_never_logged(client, outbox, scanner, caplog):
    caplog.set_level(logging.DEBUG)
    verified_user(client, outbox)
    upload(client)
    upload(client, b"%PDF-1.7 broken " + MARKER.encode(), name="x.pdf")
    assert MARKER not in caplog.text


def test_upload_rate_limit(client, outbox, scanner):
    verified_user(client, outbox)
    for _ in range(10):
        upload(client, b"not a resume", name="x.pdf")
    assert upload(client).status_code == 429


def test_employer_cannot_upload(client, outbox, scanner):
    verified_user(client, outbox, email="boss@example.com", role="employer")
    assert upload(client).status_code == 403


def test_unverified_cannot_upload(client, outbox, scanner):
    register(client, email="new@example.com")
    login(client, email="new@example.com")
    assert upload(client).status_code == 403
    assert token_from(outbox.last(to="new@example.com"))


def test_wipe_task_clears_week_old_text(client, outbox, scanner, db):
    from datetime import UTC, datetime, timedelta

    from app.models import ResumeExtraction
    from app.services.resumes import wipe_old_text

    verified_user(client, outbox)
    upload(client)
    upload(client)
    old, new = db.query(ResumeExtraction).order_by(ResumeExtraction.created_at).all()
    old.created_at = datetime.now(UTC) - timedelta(days=8)
    db.flush()
    assert wipe_old_text(db) == 1
    db.refresh(old)
    db.refresh(new)
    assert old.raw_text is None and old.wiped_at is not None and new.raw_text


class InfectedScanner:
    def scan(self, data):
        raise ResumeFileError("infected")


def test_file_is_scanned_before_it_is_read(client, outbox, app):
    app.dependency_overrides[get_resume_scanner] = lambda: InfectedScanner()
    app.dependency_overrides[get_resume_ai] = lambda: FakeProvider([])
    verified_user(client, outbox)
    r = upload(client, b"\x89PNG not even a resume", name="x.pdf")
    assert r.json()["detail"]["code"] == "infected"  # scanned first, before any parsing


def test_parsed_details_are_wiped_with_the_text(client, outbox, scanner, db):
    from datetime import UTC, datetime, timedelta

    from app.models import ResumeExtraction
    from app.services.resumes import wipe_old_text

    verified_user(client, outbox)
    applied = upload(client).json()["resume"]["id"]
    client.post(f"/api/candidate/resumes/{applied}/apply", json={"fields": {}, "lists": {}})
    upload(client)
    rows = db.query(ResumeExtraction).order_by(ResumeExtraction.created_at).all()
    db.refresh(rows[0])
    assert rows[0].fields == {} and rows[0].raw_text is None  # applied: nothing kept
    rows[1].created_at = datetime.now(UTC) - timedelta(days=8)
    db.flush()
    wipe_old_text(db)
    db.refresh(rows[1])
    assert rows[1].fields == {} and rows[1].raw_text is None  # a week old: nothing kept


def test_list_says_which_resumes_still_need_review(client, outbox, scanner):
    verified_user(client, outbox)
    first = upload(client).json()["resume"]["id"]
    upload(client)
    client.post(f"/api/candidate/resumes/{first}/discard")
    pending = {r["id"]: r["review_pending"] for r in client.get("/api/candidate/resumes").json()}
    assert pending[first] is False and list(pending.values()).count(True) == 1
