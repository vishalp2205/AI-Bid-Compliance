"""
Generate a synthetic *scanned-looking* bidder document -- a PNG, not a
text-layer PDF -- and run it through the real extraction pipeline in-memory
to prove OCR actually works, before any of it touches the app's database.

Why a PNG and not a PDF: every demo document `generate_demo_docs.py` makes
has a real PDF text layer, so PyMuPDF reads it directly and Tesseract OCR
never actually runs (see backend/app/services/extraction/pdf_reader.py --
OCR only triggers when a page has no text layer, i.e. a photocopy or a
phone photo). To *show* OCR working, the input has to genuinely have no
text layer. This script:

  1. Draws a one-page GST registration certificate with reportlab (same
     content and layout as generate_demo_docs.py's make_gst_certificate,
     for the seeded bidder "Vaigai Fabricators Private Limited").
  2. Rasterises that page to a PNG at ~200 DPI with PyMuPDF -- this is now
     an ordinary image with no embedded text, exactly like a scanned copy.
  3. Runs it through pdf_reader.extract_text -> classifier.classify ->
     field_extractor.extract_fields, the same three functions
     services/extraction/pipeline.py calls for a real upload, and prints
     what came out: is_scanned, which fields were found, their confidence,
     and that extractor == "ocr".

Every value on the certificate is fictitious -- see seeds/seed_data.py's
own disclaimer -- and the page carries the same "SPECIMEN -- SYNTHETIC
DATA" watermark as every other demo document in this repository.

    python scripts/generate_ocr_specimen.py

Writes backend/seeds/demo_docs/ocr_specimen/vaigai_gst_certificate_scanned.png
and prints the extraction result. Upload that PNG through the bid detail
page's document dropzone (any bid) to see the same pipeline run for real,
end to end, in the running app.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

import fitz  # noqa: E402  -- PyMuPDF, for rasterising the PDF page to PNG
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from app.models.enums import DocumentType  # noqa: E402
from app.services.extraction import pdf_reader  # noqa: E402
from app.services.extraction.classifier import classify  # noqa: E402
from app.services.extraction.field_extractor import extract_fields  # noqa: E402
from seeds.seed_data import STATE_TN, make_gstin  # noqa: E402

OUT_DIR = BACKEND_DIR / "seeds" / "demo_docs" / "ocr_specimen"
WATERMARK = "SPECIMEN -- SYNTHETIC DATA -- NOT A REAL DOCUMENT"

# Same bidder Phase 2's seed data already uses for BID/EQ0417/002 -- so a
# GSTIN this script's OCR pass extracts is one the platform's own portal
# verification / compliance rules already know about, not a one-off value
# invented just for this demo.
BIDDER = {
    "legal_name": "Vaigai Fabricators Private Limited",
    "trade_name": "Vaigai Fabricators",
    "pan": "AACCV9012L",
    "constitution": "private_limited",
}
GSTIN = make_gstin(STATE_TN, BIDDER["pan"])

_RASTER_ZOOM = 2.78  # ~200 DPI at A4 (72 * 2.78 ~= 200)


def _draw_watermark(c: canvas.Canvas) -> None:
    c.saveState()
    c.setFont("Helvetica-Bold", 11)
    c.setFillGray(0.72)
    c.translate(105 * mm, 20 * mm)
    c.rotate(30)
    for i in range(-2, 3):
        c.drawCentredString(0, i * 40, WATERMARK)
    c.restoreState()


def _header(c: canvas.Canvas, title: str, subtitle: str) -> None:
    c.setFont("Helvetica-Bold", 14)
    c.drawString(25 * mm, 275 * mm, title)
    c.setFont("Helvetica", 10)
    c.drawString(25 * mm, 269 * mm, subtitle)
    c.line(25 * mm, 266 * mm, 185 * mm, 266 * mm)


def _kv(c: canvas.Canvas, y_mm: float, label: str, value: str) -> None:
    c.setFont("Helvetica-Bold", 10)
    c.drawString(25 * mm, y_mm * mm, f"{label}:")
    c.setFont("Helvetica", 10)
    c.drawString(70 * mm, y_mm * mm, value)


def _render_certificate_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _draw_watermark(c)
    _header(c, "GOODS AND SERVICES TAX", "Certificate of Registration -- Form GST REG-06")
    _kv(c, 255, "GSTIN", GSTIN)
    _kv(c, 248, "Legal Name", BIDDER["legal_name"])
    _kv(c, 241, "Trade Name", BIDDER["trade_name"])
    _kv(c, 234, "Date of Registration", "01/07/2017")
    _kv(c, 227, "Constitution of Business", BIDDER["constitution"].replace("_", " ").title())
    c.showPage()
    c.save()
    return buf.getvalue()


def _rasterise_to_png(pdf_bytes: bytes) -> bytes:
    """Render the PDF's one page to a PNG -- the result has no text layer."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        page = doc[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(_RASTER_ZOOM, _RASTER_ZOOM))
        return pix.tobytes("png")
    finally:
        doc.close()


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    png_path = OUT_DIR / "vaigai_gst_certificate_scanned.png"

    pdf_bytes = _render_certificate_pdf_bytes()
    png_bytes = _rasterise_to_png(pdf_bytes)
    png_path.write_bytes(png_bytes)
    print(f"Wrote {png_path} ({len(png_bytes):,} bytes) -- no embedded text, OCR must read it.")

    # Run the exact three functions services/extraction/pipeline.py calls
    # for a real upload, directly against the PNG -- no database involved.
    text_doc = pdf_reader.extract_text(str(png_path))
    page = text_doc.pages[0]

    print()
    print(f"is_scanned:    {text_doc.is_scanned}")
    print(f"was_ocr:       {page.was_ocr}")
    print(f"ocr_available: {page.ocr_available}")
    if not page.ocr_available:
        print(
            "\nTesseract is not installed/reachable on this machine -- extraction degrades "
            "gracefully (every field routes to NEEDS_HUMAN_REVIEW) but OCR itself did not run. "
            "Install the tesseract binary to actually exercise it."
        )
        return 1

    print(f"\nOCR-recovered text ({len(page.text)} chars):")
    print("-" * 60)
    print(page.text.strip())
    print("-" * 60)

    classification = classify(text_doc.full_text)
    print(f"\nClassified as: {classification.doc_type.value} (confidence {classification.confidence:.2f})")

    fields = extract_fields(text_doc, classification.doc_type)
    print(f"\nExtracted {len(fields)} field(s):")
    ok = True
    for f in fields:
        print(f"  {f.field_key:<14} = {f.normalised_value!r:<40} confidence={f.confidence:.2f}")
    gstin_field = next((f for f in fields if f.field_key == "gstin"), None)
    if gstin_field is None:
        print("\nFAILED: no gstin field was extracted from the OCR text.")
        ok = False
    elif gstin_field.normalised_value != GSTIN:
        print(f"\nFAILED: extracted GSTIN {gstin_field.normalised_value!r} != expected {GSTIN!r}")
        ok = False
    else:
        print(f"\nOK: OCR correctly recovered the GSTIN ({GSTIN}) from a text-free scanned image.")

    if classification.doc_type != DocumentType.GST_REGISTRATION:
        print(f"\nFAILED: classified as {classification.doc_type.value}, expected gst_registration.")
        ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
