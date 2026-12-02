"""
Load the synthetic demo data.

Idempotent: run it as many times as you like. Rows are matched on their natural
business key (email, tender reference, PAN, bid reference) and updated in place
rather than duplicated, so re-seeding after a code change is safe.

    python -m seeds.run_seed              # add or update
    python -m seeds.run_seed --reset      # delete demo rows first, then load
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models import Base
from app.models.bid import Bid
from app.models.bidder import Bidder
from app.models.tender import Tender, TenderRequirement
from app.models.user import User
from seeds.seed_data import BIDDERS, BIDS, TENDERS, USERS

log = get_logger("seed")


# ---------------------------------------------------------------------------
def seed_users(db: Session) -> int:
    created = 0
    for spec in USERS:
        user = db.scalar(select(User).where(User.email == spec["email"]))
        if user is None:
            user = User(email=spec["email"], hashed_password=hash_password(settings.SEED_DEMO_PASSWORD))
            db.add(user)
            created += 1
        user.full_name = spec["full_name"]
        user.designation = spec["designation"]
        user.organisation = spec["organisation"]
        user.role = spec["role"]
        user.is_active = True
    db.commit()
    return created


def seed_tenders(db: Session) -> int:
    created = 0
    for spec in TENDERS:
        tender = db.scalar(select(Tender).where(Tender.reference_no == spec["reference_no"]))
        if tender is None:
            tender = Tender(reference_no=spec["reference_no"])
            db.add(tender)
            created += 1

        tender.title = spec["title"]
        tender.category = spec["category"]
        tender.description = spec["description"]
        tender.estimated_value_inr = spec["estimated_value_inr"]
        tender.emd_amount_inr = spec["emd_amount_inr"]
        tender.local_content_threshold_pct = spec["local_content_threshold_pct"]
        tender.msme_reserved = spec["msme_reserved"]
        tender.published_on = spec["published_on"]
        tender.bid_due_on = spec["bid_due_on"]
        db.flush()  # need tender.id below

        # Replace the requirement set wholesale -- it is derived data.
        existing = {r.rule_key: r for r in tender.requirements}
        for order, req in enumerate(spec["requirements"]):
            row = existing.get(req["rule_key"])
            if row is None:
                row = TenderRequirement(tender_id=tender.id, rule_key=req["rule_key"])
                db.add(row)
            row.category = str(req["category"])
            row.label = req["label"]
            row.is_mandatory = req.get("is_mandatory", True)
            row.weight = req.get("weight", 1.0)
            row.parameters_json = json.dumps(req["parameters"]) if req.get("parameters") else None
            row.sort_order = order
            # Seeded requirements stand in for AI extraction that an officer
            # has already reviewed, so confidence is recorded as certain.
            row.extraction_confidence = 1.0
            row.edited_by_officer = False
    db.commit()
    return created


def seed_bidders(db: Session) -> int:
    created = 0
    for spec in BIDDERS:
        bidder = db.scalar(select(Bidder).where(Bidder.pan == spec["pan"]))
        if bidder is None:
            bidder = Bidder(pan=spec["pan"])
            db.add(bidder)
            created += 1
        for field in (
            "legal_name", "trade_name", "constitution", "gstin", "udyam_number", "cin",
            "epfo_code", "esic_code", "nsic_reg_no", "startup_india_no", "is_msme",
            "msme_category", "registered_address", "state", "contact_email", "contact_phone",
        ):
            setattr(bidder, field, spec[field])
    db.commit()
    return created


def seed_bids(db: Session) -> int:
    created = 0
    for spec in BIDS:
        tender = db.scalar(select(Tender).where(Tender.reference_no == spec["tender"]))
        bidder = db.scalar(select(Bidder).where(Bidder.legal_name == spec["bidder"]))
        if tender is None or bidder is None:
            log.warning("seed_bid_skipped", extra={"bid": spec["bid_reference"]})
            continue

        bid = db.scalar(select(Bid).where(Bid.bid_reference == spec["bid_reference"]))
        if bid is None:
            bid = Bid(bid_reference=spec["bid_reference"], tender_id=tender.id, bidder_id=bidder.id)
            db.add(bid)
            created += 1
        bid.tender_id = tender.id
        bid.bidder_id = bidder.id
        bid.stage = spec["stage"]
        bid.submitted_at = bid.submitted_at or None
    db.commit()
    return created


def seed_documents(db: Session) -> int:
    """
    Ingest the synthetic PDFs from scripts/generate_demo_docs.py through the
    REAL upload pipeline -- classification, extraction, provenance -- so the
    demo is populated exactly as if an officer had uploaded them by hand.
    Skips a bid that already has documents, so re-running is still safe.
    """
    from app.core.config import settings
    from app.models.document import BidDocument
    from app.services.extraction.pipeline import run_extraction

    demo_docs_dir = Path(__file__).resolve().parent / "demo_docs"
    if not demo_docs_dir.exists():
        print(
            "No seeds/demo_docs/ directory found -- run "
            "'python scripts/generate_demo_docs.py' from the repo root first "
            "if you want the demo pre-populated with documents."
        )
        return 0

    ingested = 0
    for spec in BIDS:
        bid = db.scalar(select(Bid).where(Bid.bid_reference == spec["bid_reference"]))
        if bid is None:
            continue
        if db.scalar(select(BidDocument).where(BidDocument.bid_id == bid.id)) is not None:
            continue  # already has documents from a previous run

        bid_docs_dir = demo_docs_dir / spec["bid_reference"].replace("/", "_")
        if not bid_docs_dir.exists():
            continue

        for pdf_path in sorted(bid_docs_dir.glob("*.pdf")):
            raw = pdf_path.read_bytes()
            dest_dir = settings.storage_path / bid.id
            dest_dir.mkdir(parents=True, exist_ok=True)
            import hashlib
            import uuid
            stored_name = f"{uuid.uuid4().hex}.pdf"
            dest_path = dest_dir / stored_name
            dest_path.write_bytes(raw)

            document = BidDocument(
                bid_id=bid.id,
                original_filename=pdf_path.name,
                stored_filename=f"{bid.id}/{stored_name}",
                content_type="application/pdf",
                size_bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
            )
            db.add(document)
            db.flush()
            document.stored_path = dest_path
            run_extraction(db, document)
            ingested += 1

    return ingested


def reset_demo_rows(db: Session) -> None:
    """Delete seeded rows (cascades handle children). Leaves the schema alone."""
    for spec in BIDS:
        bid = db.scalar(select(Bid).where(Bid.bid_reference == spec["bid_reference"]))
        if bid:
            db.delete(bid)
    for spec in BIDDERS:
        row = db.scalar(select(Bidder).where(Bidder.pan == spec["pan"]))
        if row:
            db.delete(row)
    for spec in TENDERS:
        row = db.scalar(select(Tender).where(Tender.reference_no == spec["reference_no"]))
        if row:
            db.delete(row)
    for spec in USERS:
        row = db.scalar(select(User).where(User.email == spec["email"]))
        if row:
            db.delete(row)
    db.commit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed synthetic demo data.")
    parser.add_argument("--reset", action="store_true", help="delete seeded rows before loading")
    parser.add_argument(
        "--with-docs", action="store_true",
        help="also ingest the synthetic PDFs from seeds/demo_docs/ "
             "(run scripts/generate_demo_docs.py first)",
    )
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="create tables directly instead of relying on 'alembic upgrade head' (handy for tests)",
    )
    args = parser.parse_args(argv)

    configure_logging()

    if args.create_tables:
        Base.metadata.create_all(engine)

    with SessionLocal() as db:
        if args.reset:
            reset_demo_rows(db)
            print("Removed existing demo rows.")

        u = seed_users(db)
        t = seed_tenders(db)
        b = seed_bidders(db)
        d = seed_bids(db)
        docs = seed_documents(db) if args.with_docs else 0

    print(
        "Seed complete.\n"
        f"  users    : {u} created (3 total)\n"
        f"  tenders  : {t} created (3 total)\n"
        f"  bidders  : {b} created (8 total)\n"
        f"  bids     : {d} created (8 total)\n"
        + (f"  documents: {docs} ingested (uploaded, classified and extracted)\n" if args.with_docs else "")
        + f"\nSign in with any of these -- password: {settings.SEED_DEMO_PASSWORD}\n"
        "  officer@demo.codestrix.in   (Procurement Officer)\n"
        "  admin@demo.codestrix.in     (Administrator)\n"
        "  viewer@demo.codestrix.in    (Auditor, read-only)\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
