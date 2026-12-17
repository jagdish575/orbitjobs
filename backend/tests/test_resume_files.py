import io
import socket
import struct
import threading
import zipfile

import pytest
from docx import Document
from pypdf import PdfWriter

from app.resume.clamav import ClamdScanner, get_scanner
from app.resume.files import MAX_BYTES, ResumeFileError, check_file


def pdf_bytes(pages=1, js=False, encrypt=False, attachment=False) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    if js:
        from pypdf.actions import JavaScript

        writer.add_open_action(JavaScript("app.alert('hi');"))
    if attachment:
        writer.add_attachment("note.txt", b"hello")
    if encrypt:
        writer.encrypt("secret")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def docx_bytes(extra: dict[str, bytes] | None = None) -> bytes:
    doc = Document()
    doc.add_paragraph("Jane Doe — Python developer")
    out = io.BytesIO()
    doc.save(out)
    if not extra:
        return out.getvalue()
    src = zipfile.ZipFile(io.BytesIO(out.getvalue()))
    rebuilt = io.BytesIO()
    with zipfile.ZipFile(rebuilt, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            dst.writestr(item, src.read(item.filename))
        for name, data in extra.items():
            dst.writestr(name, data)
    return rebuilt.getvalue()


def code_of(data: bytes) -> str:
    with pytest.raises(ResumeFileError) as err:
        check_file(data)
    return err.value.code


def test_valid_files_pass():
    assert check_file(pdf_bytes()) == "pdf"
    assert check_file(docx_bytes()) == "docx"


def test_size_limit():
    assert code_of(b"%PDF-" + b"0" * MAX_BYTES) == "too_large"


@pytest.mark.parametrize(
    "data",
    [
        b"\x89PNG\r\n\x1a\n" + b"0" * 100,  # an image renamed .pdf
        b"hello world, plain text",
        b"PK\x03\x04" + b"0" * 100,  # a broken zip
    ],
)
def test_unsupported_content(data):
    assert code_of(data) == "unsupported_type"


def test_zip_that_is_not_a_word_document():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("readme.txt", "hi")
    assert code_of(out.getvalue()) == "unsupported_type"


def test_pdf_active_content_and_encryption():
    assert code_of(pdf_bytes(js=True)) == "active_content"
    assert code_of(pdf_bytes(attachment=True)) == "active_content"
    assert code_of(pdf_bytes(encrypt=True)) == "encrypted"
    assert code_of(pdf_bytes(pages=51)) == "too_many_pages"


def test_docx_with_macros_is_refused():
    assert code_of(docx_bytes({"word/vbaProject.bin": b"\x00" * 64})) == "macros"


def test_docx_zip_bomb_is_refused():
    assert code_of(docx_bytes({"word/media/huge.bin": b"\x00" * 60_000_000})) == "archive_too_large"


def test_docx_with_unsafe_paths_is_refused():
    assert code_of(docx_bytes({"../evil.txt": b"x"})) == "unsupported_type"


class FakeClamd:
    """A local stand-in speaking clamd's INSTREAM protocol."""

    def __init__(self, reply: bytes):
        self.reply = reply
        self.received = b""
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        conn, _ = self.sock.accept()
        with conn:
            command = b""
            while not command.endswith(b"\0"):
                command += conn.recv(1)
            assert command == b"zINSTREAM\0"
            while True:
                (size,) = struct.unpack(">I", self._read(conn, 4))
                if size == 0:
                    break
                self.received += self._read(conn, size)
            conn.sendall(self.reply)

    @staticmethod
    def _read(conn, n):
        buf = b""
        while len(buf) < n:
            buf += conn.recv(n - len(buf))
        return buf


def test_clamd_clean_and_infected():
    clean = FakeClamd(b"stream: OK\0")
    ClamdScanner("127.0.0.1", clean.port).scan(b"abc" * 10_000)
    assert clean.received == b"abc" * 10_000

    infected = FakeClamd(b"stream: Eicar-Test-Signature FOUND\0")
    with pytest.raises(ResumeFileError) as err:
        ClamdScanner("127.0.0.1", infected.port).scan(b"X5O!P%")
    assert err.value.code == "infected"


def test_clamd_unreachable_is_scan_unavailable():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # closed again before the scan
    with pytest.raises(ResumeFileError) as err:
        ClamdScanner("127.0.0.1", port, timeout=1).scan(b"x")
    assert err.value.code == "scan_unavailable"


def test_clamd_error_reply_is_scan_unavailable():
    broken = FakeClamd(b"INSTREAM size limit exceeded. ERROR\0")
    with pytest.raises(ResumeFileError) as err:
        ClamdScanner("127.0.0.1", broken.port).scan(b"x")
    assert err.value.code == "scan_unavailable"


def test_get_scanner_fails_closed():
    from app.core.config import get_settings

    base = get_settings()
    required = base.model_copy(update={"CLAMAV_HOST": "", "RESUME_SCAN_REQUIRED": True})
    with pytest.raises(ResumeFileError) as err:
        get_scanner(required)
    assert err.value.code == "scan_unavailable"
    optional = base.model_copy(update={"CLAMAV_HOST": "", "RESUME_SCAN_REQUIRED": False})
    assert get_scanner(optional) is None
    configured = base.model_copy(update={"CLAMAV_HOST": "clamav", "CLAMAV_PORT": 3310})
    assert isinstance(get_scanner(configured), ClamdScanner)


CLAMD = __import__("os").environ.get("CLAMD_TEST_HOST", "")


@pytest.mark.skipif(not CLAMD, reason="set CLAMD_TEST_HOST=host:port to test against a real clamd")
def test_real_clamd_finds_eicar_and_passes_clean_files():
    host, _, port = CLAMD.partition(":")
    scanner = ClamdScanner(host, int(port or 3310), timeout=30)
    scanner.scan(pdf_bytes())  # a clean file passes
    # The EICAR test string: harmless by design, detected by every scanner. Built at runtime
    # so this source file is never flagged itself.
    eicar = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    with pytest.raises(ResumeFileError) as err:
        scanner.scan(eicar.encode())
    assert err.value.code == "infected"


def pdf_with_hidden_action(action: bytes) -> bytes:
    """A valid PDF whose page annotation carries `action`, stored inside a Flate-compressed
    object stream (PDF 1.5), so the raw file bytes never show /JavaScript or /Launch."""
    import zlib

    annot = b"<< /Type /Annot /Subtype /Link /Rect [0 0 100 100] /A " + action + b" >>"
    objstm_body = b"5 0 " + annot
    objstm = zlib.compress(objstm_body)
    head = b"%PDF-1.5\n"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Annots [5 0 R] >>",
    ]
    out, offsets = bytearray(head), {}
    for n, body in enumerate(objs, start=1):
        offsets[n] = len(out)
        out += b"%d 0 obj\n" % n + body + b"\nendobj\n"
    offsets[4] = len(out)
    out += (
        b"4 0 obj\n<< /Type /ObjStm /N 1 /First 4 /Filter /FlateDecode /Length %d >>\nstream\n"
        % len(objstm)
        + objstm
        + b"\nendstream\nendobj\n"
    )
    offsets[6] = len(out)
    rows = [b"\x00" + (0).to_bytes(4, "big") + b"\xff\xff"]
    for n in (1, 2, 3, 4):
        rows.append(b"\x01" + offsets[n].to_bytes(4, "big") + b"\x00\x00")
    rows.append(b"\x02" + (4).to_bytes(4, "big") + b"\x00\x00")  # obj 5 lives in stream 4
    rows.append(b"\x01" + offsets[6].to_bytes(4, "big") + b"\x00\x00")
    xref = b"".join(rows)
    out += (
        b"6 0 obj\n<< /Type /XRef /Size 7 /W [1 4 2] /Root 1 0 R /Length %d >>\nstream\n"
        % len(xref)
        + xref
        + b"\nendstream\nendobj\n"
    )
    out += b"startxref\n%d\n%%%%EOF\n" % offsets[6]
    return bytes(out)


@pytest.mark.parametrize(
    "action",
    [
        b"<< /S /JavaScript /JS (app.alert(1)) >>",
        b"<< /S /Launch /F (calc.exe) >>",
    ],
)
def test_active_content_hidden_in_object_streams_is_found(action):
    data = pdf_with_hidden_action(action)
    assert b"/JavaScript" not in data and b"/Launch" not in data  # really hidden from a byte scan
    assert code_of(data) == "active_content"


def test_plain_link_annotation_in_object_stream_is_fine():
    data = pdf_with_hidden_action(b"<< /S /URI /URI (https://example.com) >>")
    assert check_file(data) == "pdf"
