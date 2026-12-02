"""File upload safety: extension allowlist, size cap, magic-byte checks,
filename sanitisation, and best-effort delete."""

from __future__ import annotations

import io
import uuid

import pytest
from fastapi import UploadFile

from app.core.config import settings
from app.services.storage import (
    UploadRejected,
    delete_stored_file,
    sanitise_filename,
    save_upload,
)

_PDF_MAGIC = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + b"x" * 64


def _upload(filename: str, content: bytes, content_type: str = "application/pdf") -> UploadFile:
    return UploadFile(file=io.BytesIO(content), filename=filename, headers=None)


def test_rejects_a_disallowed_extension() -> None:
    with pytest.raises(UploadRejected, match="not accepted"):
        save_upload(str(uuid.uuid4()), _upload("malware.exe", _PDF_MAGIC), _PDF_MAGIC)


def test_rejects_an_empty_file() -> None:
    with pytest.raises(UploadRejected, match="empty"):
        save_upload(str(uuid.uuid4()), _upload("blank.pdf", b""), b"")


def test_rejects_a_file_over_the_size_cap() -> None:
    oversized = b"%PDF-" + b"0" * (settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    with pytest.raises(UploadRejected, match="MB"):
        save_upload(str(uuid.uuid4()), _upload("huge.pdf", oversized), oversized)


def test_rejects_a_renamed_file_whose_content_does_not_match_its_extension() -> None:
    fake_pdf = b"this is actually a plain text file, not a PDF" + b"." * 40
    with pytest.raises(UploadRejected, match="does not match"):
        save_upload(str(uuid.uuid4()), _upload("sneaky.pdf", fake_pdf), fake_pdf)


def test_accepts_a_genuine_pdf() -> None:
    stored = save_upload(str(uuid.uuid4()), _upload("gst_certificate.pdf", _PDF_MAGIC), _PDF_MAGIC)
    assert stored.original_filename == "gst_certificate.pdf"
    assert stored.absolute_path.exists()
    assert stored.sha256

    delete_stored_file(stored.relative_path)
    assert not stored.absolute_path.exists()


def test_sanitises_a_path_traversal_attempt_in_the_filename() -> None:
    cleaned = sanitise_filename("../../etc/passwd.pdf")
    assert ".." not in cleaned
    assert "/" not in cleaned


def test_sanitises_an_empty_or_dotfile_name() -> None:
    assert sanitise_filename("") != ""
    assert sanitise_filename(".hidden") != ".hidden"


def test_delete_of_a_missing_file_does_not_raise() -> None:
    # relative_path that was never written to disk.
    delete_stored_file(f"{uuid.uuid4()}/{uuid.uuid4()}.pdf")


def test_delete_swallows_an_os_error_instead_of_propagating(monkeypatch: pytest.MonkeyPatch) -> None:
    from pathlib import Path

    def _boom(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError("Operation not permitted")

    monkeypatch.setattr(Path, "unlink", _boom)
    # Must not raise -- delete_stored_file's whole contract is "never raises".
    delete_stored_file("some-bid/some-file.pdf")
