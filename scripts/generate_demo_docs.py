"""
Generate synthetic bidder documents for the seeded demo bids.

Every PDF this script produces is clearly watermarked "SPECIMEN -- SYNTHETIC
DATA" on every page, and every name, number and address is fictitious --
see backend/seeds/seed_data.py for the source data and its own disclaimer.

    python scripts/generate_demo_docs.py

Writes into backend/seeds/demo_docs/<bid_reference>/. Re-run any time; it
overwrites what it made before rather than accumulating stale copies.

Run from the repository root, or anywhere -- the output path is resolved
relative to this file, not the working directory.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from seeds.seed_data import BIDDERS, BIDS  # noqa: E402

OUT_DIR = BACKEND_DIR / "seeds" / "demo_docs"

WATERMARK = "SPECIMEN -- SYNTHETIC DATA -- NOT A REAL DOCUMENT"


def _watermarked_canvas(path: Path) -> canvas.Canvas:
    c = canvas.Canvas(str(path), pagesize=A4)
    return c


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


def make_pan_card(path: Path, bidder: dict) -> None:
    c = _watermarked_canvas(path)
    _draw_watermark(c)
    _header(c, "INCOME TAX DEPARTMENT", "GOVT. OF INDIA -- Permanent Account Number")
    _kv(c, 255, "Permanent Account Number", bidder["pan"])
    _kv(c, 248, "Name", bidder["legal_name"].upper())
    _kv(c, 241, "Date of Birth / Incorporation", "01/04/2015")
    c.showPage()
    c.save()


def make_gst_certificate(path: Path, bidder: dict) -> None:
    c = _watermarked_canvas(path)
    _draw_watermark(c)
    _header(c, "GOODS AND SERVICES TAX", "Certificate of Registration -- Form GST REG-06")
    _kv(c, 255, "GSTIN", bidder["gstin"])
    _kv(c, 248, "Legal Name", bidder["legal_name"])
    _kv(c, 241, "Trade Name", bidder.get("trade_name") or bidder["legal_name"])
    _kv(c, 234, "Date of Registration", "01/07/2017")
    _kv(c, 227, "Constitution of Business", (bidder.get("constitution") or "").replace("_", " ").title())
    c.showPage()
    c.save()


def make_udyam_certificate(path: Path, bidder: dict) -> None:
    c = _watermarked_canvas(path)
    _draw_watermark(c)
    _header(c, "UDYAM REGISTRATION CERTIFICATE", "Ministry of Micro, Small and Medium Enterprises")
    _kv(c, 255, "Udyam Registration Number", bidder["udyam_number"])
    _kv(c, 248, "Name of Enterprise", bidder["legal_name"])
    _kv(c, 241, "Major Activity", "Manufacturing")
    _kv(c, 234, "Date of Incorporation / Registration", "01/04/2019")
    c.showPage()
    c.save()


def make_incorporation_certificate(path: Path, bidder: dict) -> None:
    c = _watermarked_canvas(path)
    _draw_watermark(c)
    _header(c, "CERTIFICATE OF INCORPORATION", "Registrar of Companies, under the Companies Act, 2013")
    _kv(c, 255, "Corporate Identity Number", bidder["cin"])
    _kv(c, 248, "Name of the Company", bidder["legal_name"])
    _kv(c, 241, "Date of Incorporation", "15/03/2015")
    c.showPage()
    c.save()


def make_work_order(path: Path, bidder: dict) -> None:
    c = _watermarked_canvas(path)
    _draw_watermark(c)
    _header(c, "WORK ORDER", f"Issued to {bidder['legal_name']}")
    _kv(c, 255, "Work Order No.", "WO/2024/00417")
    _kv(c, 248, "Order Value", "Rs. 95,00,000")
    _kv(c, 241, "Scope of Work", "Supply and installation of process equipment")
    _kv(c, 234, "Order Date", "12/09/2024")
    c.showPage()
    c.save()


def make_solvency_certificate(path: Path, bidder: dict) -> None:
    c = _watermarked_canvas(path)
    _draw_watermark(c)
    _header(c, "BANKER'S SOLVENCY CERTIFICATE", "Issued on the letterhead of the bidder's banker")
    c.setFont("Helvetica", 10)
    c.drawString(25 * mm, 255 * mm, f"This is to certify that {bidder['legal_name']} is solvent")
    _kv(c, 248, "Solvency Amount", "Rs. 95,00,000")
    _kv(c, 241, "Certificate Date", "10/01/2026")
    c.showPage()
    c.save()


# Which documents each archetype gets, beyond the identity documents every
# bidder gets (PAN, GST, and Udyam/incorporation as applicable). Kept small
# and representative rather than exhaustive -- the point is to exercise the
# classifier, the extractor and the portal cross-checks end to end, not to
# fabricate a complete tender submission for every bidder.
_EXTRA_DOCS = {
    "clean": [make_work_order, make_solvency_certificate],
    "borderline": [make_solvency_certificate],
    "mismatch": [make_work_order],
    "critical": [],
}

# Archetype lookup -- duplicated from seeds/seed_data.py's structure rather
# than imported, because the archetype label is demo-authoring metadata that
# deliberately does not exist on the Bidder model or anywhere the
# verification logic can see it. See services/portals/fixtures.py.
_ARCHETYPE_BY_NAME = {
    "Kaveri Process Equipments Private Limited": "clean",
    "Nilgiri Industrial Services LLP": "clean",
    "Vaigai Fabricators Private Limited": "borderline",
    "Adyar Engineering Works": "borderline",
    "Thamirabarani Valves Private Limited": "mismatch",
    "Palar Instrumentation Solutions": "mismatch",
    "Coromandel Heavy Fabrication Private Limited": "critical",
    "Sethu Techno Traders": "critical",
}


def generate_for_bidder(bidder: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []

    pan_path = out_dir / "pan_card.pdf"
    make_pan_card(pan_path, bidder)
    made.append(pan_path)

    gst_path = out_dir / "gst_registration.pdf"
    make_gst_certificate(gst_path, bidder)
    made.append(gst_path)

    if bidder.get("udyam_number"):
        udyam_path = out_dir / "udyam_certificate.pdf"
        make_udyam_certificate(udyam_path, bidder)
        made.append(udyam_path)

    if bidder.get("cin"):
        cin_path = out_dir / "incorporation_certificate.pdf"
        make_incorporation_certificate(cin_path, bidder)
        made.append(cin_path)

    archetype = _ARCHETYPE_BY_NAME.get(bidder["legal_name"], "clean")
    for i, maker in enumerate(_EXTRA_DOCS.get(archetype, [])):
        path = out_dir / f"{maker.__name__.replace('make_', '')}_{i}.pdf"
        maker(path, bidder)
        made.append(path)

    return made


def main() -> int:
    bidders_by_name = {b["legal_name"]: b for b in BIDDERS}
    total = 0

    for bid in BIDS:
        bidder = bidders_by_name[bid["bidder"]]
        out_dir = OUT_DIR / bid["bid_reference"].replace("/", "_")
        made = generate_for_bidder(bidder, out_dir)
        total += len(made)
        print(f"  {bid['bid_reference']:20s} {bid['bidder']:50s} {len(made)} document(s)")

    print(f"\nGenerated {total} synthetic documents under {OUT_DIR.relative_to(REPO_ROOT)}/")
    print("Every page is watermarked 'SPECIMEN -- SYNTHETIC DATA'. No real document was used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
