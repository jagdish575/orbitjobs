"""Resume file checks. The file's content decides its type, never its name. Anything that could
run code (PDF scripts, launch actions, embedded files, Office macros) or exhaust resources
(huge archives, very long PDFs) is refused before it is stored or parsed."""

import io
import re
import zipfile
from typing import Literal

MAX_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 50
MAX_ZIP_ENTRIES = 1000
MAX_UNCOMPRESSED = 50 * 1024 * 1024

Kind = Literal["pdf", "docx"]
MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

MAX_PDF_OBJECTS = 20_000
_ACTIVE_KEYS = {
    "/JS",
    "/JavaScript",
    "/Launch",
    "/EmbeddedFile",
    "/EmbeddedFiles",
    "/RichMedia",
    "/XFA",
}
_ACTIVE_ACTIONS = {"/JavaScript", "/Launch", "/ImportData", "/Rendition", "/GoToE"}
_PDF_ACTIVE = re.compile(rb"/(?:JavaScript|JS|Launch|EmbeddedFiles?|RichMedia|XFA)(?![A-Za-z0-9])")


class ResumeFileError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def sniff(data: bytes) -> Kind:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "docx"
    raise ResumeFileError("unsupported_type")


def _check_docx(data: bytes) -> None:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        entries = archive.infolist()
    except (zipfile.BadZipFile, ValueError, OSError):
        raise ResumeFileError("unsupported_type") from None
    names = [e.filename for e in entries]
    if any(n.startswith(("/", "\\")) or ".." in re.split(r"[\\/]", n) for n in names):
        raise ResumeFileError("unsupported_type")
    # Sizes come from the archive headers; nothing is decompressed to measure it.
    if len(entries) > MAX_ZIP_ENTRIES or sum(e.file_size for e in entries) > MAX_UNCOMPRESSED:
        raise ResumeFileError("archive_too_large")
    lowered = [n.lower() for n in names]
    if any(n.endswith("vbaproject.bin") or n.endswith("vbadata.xml") for n in lowered):
        raise ResumeFileError("macros")
    if "[content_types].xml" not in lowered or "word/document.xml" not in lowered:
        raise ResumeFileError("unsupported_type")
    content_types = archive.read(names[lowered.index("[content_types].xml")])
    if b"macroEnabled" in content_types:
        raise ResumeFileError("macros")


def _check_pdf(data: bytes) -> None:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ResumeFileError("encrypted")
        pages = len(reader.pages)
        catalog = reader.trailer["/Root"]
        names = catalog.get("/Names") or {}
        structural = "/OpenAction" in catalog and "/JS" in str(catalog.get("/OpenAction"))
        structural = structural or "/JavaScript" in names or "/EmbeddedFiles" in names
    except ResumeFileError:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, OSError, RecursionError):
        raise ResumeFileError("unsupported_type") from None
    if pages > MAX_PDF_PAGES:
        raise ResumeFileError("too_many_pages")
    if structural or _PDF_ACTIVE.search(data) or _active_objects(reader):
        raise ResumeFileError("active_content")


def _active_objects(reader) -> bool:
    """Look inside every object pypdf can resolve, including those packed into compressed
    object streams, where a byte scan of the file cannot see them."""
    from pypdf.errors import PyPdfError
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject

    refs = [(num, gen) for gen, table in reader.xref.items() for num in table]
    refs += [(num, 0) for num in getattr(reader, "xref_objStm", {})]
    if len(refs) > MAX_PDF_OBJECTS:
        raise ResumeFileError("unsupported_type")
    for num, gen in refs:
        try:
            obj = reader.get_object(IndirectObject(num, gen, reader))
        except (PyPdfError, ValueError, KeyError, TypeError, OSError, RecursionError):
            continue
        if _active_value(obj, 0, DictionaryObject, ArrayObject, IndirectObject):
            return True
    return False


def _active_value(value, depth: int, dict_type, array_type, indirect_type) -> bool:
    """Check a value and the dictionaries and arrays nested directly inside it. References to
    other objects are not followed: every object is visited on its own."""
    if depth > 32 or isinstance(value, indirect_type):
        return False
    if isinstance(value, dict_type):
        if _ACTIVE_KEYS & set(value.keys()):
            return True
        if value.get("/S") in _ACTIVE_ACTIONS or value.get("/Type") == "/EmbeddedFile":
            return True
        return any(
            _active_value(v, depth + 1, dict_type, array_type, indirect_type)
            for v in value.values()
        )
    if isinstance(value, array_type):
        return any(_active_value(v, depth + 1, dict_type, array_type, indirect_type) for v in value)
    return False


def check_file(data: bytes) -> Kind:
    if len(data) > MAX_BYTES:
        raise ResumeFileError("too_large")
    kind = sniff(data)
    if kind == "pdf":
        _check_pdf(data)
    else:
        _check_docx(data)
    return kind
