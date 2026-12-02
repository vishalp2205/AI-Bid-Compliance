"""
Low-level PDF access: per-page text, OCR fallback, and page rendering for the
document viewer.

A page is treated as "scanned" when PyMuPDF finds no text layer on it -- a
photocopy or a phone photo saved as PDF has no selectable text, only an
image. For those pages we OCR with Tesseract. If Tesseract is not installed
on this machine, extraction does not crash: the page is returned with empty
text and `ocr_available=False`, and the caller routes every field that would
have come from that page to NEEDS_HUMAN_REVIEW rather than guessing.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import fitz  # PyMuPDF

from app.core.logging import get_logger

log = get_logger(__name__)

# A page below this many characters of native text is treated as scanned.
_TEXT_LAYER_THRESHOLD = 20

# Rendered at this zoom for OCR and for the viewer -- ~144 DPI, legible
# without producing enormous images for a multi-page bundle.
_RENDER_ZOOM = 2.0


@dataclass
class PageText:
    page_number: int          # 1-indexed, matches what an officer sees on screen
    text: str
    was_ocr: bool
    ocr_available: bool = True
    width_pt: float = 0.0
    height_pt: float = 0.0


@dataclass
class DocumentText:
    page_count: int
    pages: list[PageText] = field(default_factory=list)
    is_scanned: bool = False  # true if ANY page needed OCR

    @property
    def full_text(self) -> str:
        return "\n".join(p.text for p in self.pages)


def _try_ocr(pix: fitz.Pixmap) -> tuple[str, bool]:
    """Return (text, ocr_was_available). Never raises."""
    try:
        import pytesseract
        from PIL import Image

        image = Image.open(io.BytesIO(pix.tobytes("png")))
        text = pytesseract.image_to_string(image)
        return text, True
    except Exception as exc:  # noqa: BLE001 -- tesseract missing, or any OCR failure
        log.warning("ocr_unavailable", extra={"reason": type(exc).__name__, "detail": str(exc)[:200]})
        return "", False


def extract_text(pdf_path: str) -> DocumentText:
    """Read every page of a PDF, OCR-ing any page with no native text layer."""
    doc = fitz.open(pdf_path)
    try:
        pages: list[PageText] = []
        any_scanned = False

        for index in range(doc.page_count):
            page = doc[index]
            native_text = page.get_text("text")
            rect = page.rect

            if len(native_text.strip()) >= _TEXT_LAYER_THRESHOLD:
                pages.append(
                    PageText(
                        page_number=index + 1,
                        text=native_text,
                        was_ocr=False,
                        width_pt=rect.width,
                        height_pt=rect.height,
                    )
                )
                continue

            any_scanned = True
            pix = page.get_pixmap(matrix=fitz.Matrix(_RENDER_ZOOM, _RENDER_ZOOM))
            ocr_text, ocr_available = _try_ocr(pix)
            pages.append(
                PageText(
                    page_number=index + 1,
                    text=ocr_text,
                    was_ocr=True,
                    ocr_available=ocr_available,
                    width_pt=rect.width,
                    height_pt=rect.height,
                )
            )

        return DocumentText(page_count=doc.page_count, pages=pages, is_scanned=any_scanned)
    finally:
        doc.close()


def search_for_span(pdf_path: str, page_number: int, quoted_span: str) -> tuple[float, float, float, float] | None:
    """
    Locate the bounding box of `quoted_span` on a native-text page, as
    fractions of the page's width/height (0..1) so the frontend can position
    a highlight without knowing the page's point size.

    Returns None if the page has no text layer (a scanned page whose text
    came from OCR has no reliable per-character geometry) or the span isn't
    found -- the caller then falls back to a page-level highlight rather than
    drawing a box in the wrong place.
    """
    doc = fitz.open(pdf_path)
    try:
        if page_number < 1 or page_number > doc.page_count:
            return None
        page = doc[page_number - 1]
        hits = page.search_for(quoted_span.strip())
        if not hits:
            return None
        rect = hits[0]
        page_rect = page.rect
        return (
            rect.x0 / page_rect.width,
            rect.y0 / page_rect.height,
            rect.x1 / page_rect.width,
            rect.y1 / page_rect.height,
        )
    except Exception as exc:  # noqa: BLE001 -- never let a viewer request 500
        log.warning("bbox_search_failed", extra={"reason": str(exc)[:200]})
        return None
    finally:
        doc.close()


def render_page_png(pdf_path: str, page_number: int) -> bytes:
    """Render one page as a PNG, for the document viewer."""
    doc = fitz.open(pdf_path)
    try:
        if page_number < 1 or page_number > doc.page_count:
            raise ValueError(f"Page {page_number} does not exist in this document.")
        page = doc[page_number - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(_RENDER_ZOOM, _RENDER_ZOOM))
        return pix.tobytes("png")
    finally:
        doc.close()
