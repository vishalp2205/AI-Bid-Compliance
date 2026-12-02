"""
File storage for bidder uploads.

Everything a submission bundle touches is untrusted input from outside the
organisation, so this module is deliberately paranoid: the extension is
checked against an allowlist, the size is capped, the filename is sanitised
before it ever touches the filesystem, and every file is stored under a
random name with the bid's id as a directory -- so one bidder's files can
never collide with, or be confused for, another's.

What this module does NOT do: virus scanning. `scan_hook()` below is the
integration point for one (ClamAV, a cloud AV API); it is a stub that always
returns "clean" so the upload path is complete and honest about what remains
to be wired up before a real deployment.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.logging import get_logger

# Sniff the first few bytes so a renamed .exe can't pass as a .pdf just
# because of its extension. Values are the standard magic-number prefixes.
_MAGIC_BYTES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".tif": (b"II*\x00", b"MM\x00*"),
    ".tiff": (b"II*\x00", b"MM\x00*"),
}


log = get_logger(__name__)


class UploadRejected(Exception):
    """Raised for any reason an upload should not be accepted. Carries a
    message safe to show the officer directly."""


@dataclass
class StoredFile:
    stored_filename: str      # random name on disk, unique within the bid's directory
    relative_path: str        # path under STORAGE_DIR, recorded on BidDocument
    absolute_path: Path
    original_filename: str    # sanitised, for display only -- never used as a path
    content_type: str | None
    size_bytes: int
    sha256: str


def sanitise_filename(name: str) -> str:
    """
    Strip anything that isn't safe to display or log.

    This is for DISPLAY only. The file on disk always gets a fresh random
    name (see save_upload) -- the sanitised original is never used to build a
    path, which is what actually prevents path traversal.
    """
    name = unicodedata.normalize("NFKC", name)
    name = name.replace("\\", "/").rsplit("/", 1)[-1]  # drop any directory part
    name = re.sub(r"[^\w.\- ]", "_", name, flags=re.UNICODE)
    name = name.strip(" .")
    return name[:255] or "unnamed"


def scan_hook(_path: Path) -> tuple[bool, str]:
    """
    Virus-scan integration point.

    Returns (is_clean, detail). Always clean in this prototype -- wiring a
    real scanner (ClamAV via clamd, or a cloud AV API) means replacing this
    one function and nothing else, since every upload already routes through
    it before the row is committed.
    """
    return True, "not scanned (no scanner configured in this deployment)"


def _check_magic_bytes(extension: str, head: bytes) -> None:
    expected = _MAGIC_BYTES.get(extension)
    if expected and not any(head.startswith(sig) for sig in expected):
        raise UploadRejected(
            f"This file's content does not match a {extension} file. "
            "It may be mislabelled or corrupted."
        )


def save_upload(bid_id: str, upload: UploadFile, raw: bytes) -> StoredFile:
    """
    Validate and persist one uploaded file. Raises UploadRejected with a
    message suitable to show the officer directly; never raises a bare
    exception for an ordinary bad-input case.
    """
    original = sanitise_filename(upload.filename or "unnamed")
    extension = Path(original).suffix.lower()

    if extension not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(settings.ALLOWED_UPLOAD_EXTENSIONS)
        raise UploadRejected(f"'{extension or '(no extension)'}' is not accepted. Allowed types: {allowed}.")

    size = len(raw)
    if size == 0:
        raise UploadRejected("The file is empty.")
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if size > max_bytes:
        raise UploadRejected(f"The file is {size / 1_048_576:.1f} MB, over the {settings.MAX_UPLOAD_MB} MB limit.")

    _check_magic_bytes(extension, raw[:16])

    bid_dir = settings.storage_path / bid_id
    bid_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{extension}"
    absolute_path = bid_dir / stored_name
    absolute_path.write_bytes(raw)

    is_clean, scan_detail = scan_hook(absolute_path)
    if not is_clean:
        absolute_path.unlink(missing_ok=True)
        raise UploadRejected(f"This file failed the security scan: {scan_detail}")

    return StoredFile(
        stored_filename=stored_name,
        relative_path=f"{bid_id}/{stored_name}",
        absolute_path=absolute_path,
        original_filename=original,
        content_type=upload.content_type,
        size_bytes=size,
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def delete_stored_file(relative_path: str) -> None:
    """Best-effort delete. Never raises -- a missing file, a permissions
    hiccup, or a locked file (e.g. another process/mount holding it open)
    should not block deleting the document's database record. Failures are
    logged and swallowed rather than propagated.
    """
    target = settings.storage_path / relative_path
    try:
        target.unlink(missing_ok=True)
    except OSError as exc:
        log.warning(
            "stored_file_delete_failed",
            extra={"path": str(target), "error": str(exc)},
        )
