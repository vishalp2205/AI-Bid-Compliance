"""
Renders one bid's compliance dashboard as a downloadable PDF -- the
"auditable record of verification and compliance checks" the brief asks
for, in a form an officer can attach to a file or print. Uses reportlab's
Platypus flowables (SimpleDocTemplate + Table/Paragraph) rather than the raw
canvas API `scripts/generate_demo_docs.py` uses -- that script draws a
handful of fixed-layout specimen certificates; this report has
variable-length tables and paragraphs (however many rule results and
whatever length AI narrative a given bid happens to have), which is exactly
what Platypus's automatic pagination and text-wrapping exist for. Same
library, no new dependency.

No GoI emblem, no GeM/CPCL logo, and the same "not an official Government of
India system" / "simulated" disclaimers used throughout the frontend appear
on every report, for the same legal reason noted in the Phase 1 handoff.
"""

from __future__ import annotations

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.db.base import utcnow
from app.models.bid import Bid, Score
from app.models.recommendation import AiRecommendation
from app.models.verification import RuleResult

_RISK_COLORS = {
    "low": colors.HexColor("#1a7a3c"),
    "medium": colors.HexColor("#b8860b"),
    "high": colors.HexColor("#c9622a"),
    "critical": colors.HexColor("#b3261e"),
}

_OUTCOME_COLORS = {
    "PASS": colors.HexColor("#1a7a3c"),
    "FAIL": colors.HexColor("#b3261e"),
    "WARN": colors.HexColor("#b8860b"),
    "NEEDS_HUMAN_REVIEW": colors.HexColor("#b8860b"),
    "NOT_APPLICABLE": colors.HexColor("#666666"),
}


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("ReportTitle", parent=styles["Title"], fontSize=16, spaceAfter=4))
    styles.add(ParagraphStyle("Meta", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#555555")))
    styles.add(ParagraphStyle("SectionHeading", parent=styles["Heading2"], fontSize=12, spaceBefore=14, spaceAfter=6))
    styles.add(ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=13))
    styles.add(ParagraphStyle("Disclaimer", parent=styles["Normal"], fontSize=7.5, textColor=colors.HexColor("#777777"), leading=10))
    return styles


def generate_compliance_report_pdf(
    bid: Bid, score: Score | None, rule_results: list[RuleResult],
    recommendation: AiRecommendation | None, generated_by: str,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=16 * mm,
        title=f"Compliance Report - {bid.bid_reference}",
    )
    styles = _styles()
    story = []

    story.append(Paragraph("Bid Compliance Verification Report", styles["ReportTitle"]))
    story.append(Paragraph(
        f"Bid {bid.bid_reference} &middot; Tender {bid.tender.reference_no} -- {bid.tender.title} &middot; "
        f"Bidder: {bid.bidder.legal_name}",
        styles["Meta"],
    ))
    story.append(Paragraph(
        f"Generated {utcnow().strftime('%d %b %Y, %H:%M UTC')} by {generated_by}",
        styles["Meta"],
    ))
    story.append(Spacer(1, 10))

    if score is None:
        story.append(Paragraph(
            "This bid has not yet been through compliance evaluation. No score, rule results, "
            "or recommendation are available.", styles["Body"],
        ))
    else:
        story.append(Paragraph("Compliance score", styles["SectionHeading"]))
        risk_color = _RISK_COLORS.get(score.risk_level, colors.black)
        score_table = Table(
            [
                ["Overall score", f"{float(score.overall_score):.1f} / 100"],
                ["Risk level", Paragraph(f'<font color="{risk_color.hexval()}"><b>{score.risk_level.upper()}</b></font>', styles["Body"])],
                ["Statutory", f"{float(score.statutory_score):.1f}"],
                ["Tender pre-qualification", f"{float(score.tender_pq_score):.1f}"],
                ["Technical", f"{float(score.technical_score):.1f}"],
                ["Financial instrument", f"{float(score.financial_instrument_score):.1f}"],
                ["Integrity", f"{float(score.integrity_score):.1f}"],
                ["Checks", f"{score.checks_passed} passed / {score.checks_failed} failed / "
                           f"{score.checks_needing_review} need review / {score.checks_total} total"],
                ["Rule pack version", score.rule_pack_version or "-"],
            ],
            colWidths=[55 * mm, 110 * mm],
        )
        score_table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#dddddd")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ]))
        story.append(score_table)

        if score.risk_override_reason:
            story.append(Spacer(1, 6))
            story.append(Paragraph(f"<b>Risk override:</b> {score.risk_override_reason}", styles["Body"]))

        story.append(Paragraph("Rule results", styles["SectionHeading"]))
        header = ["Category", "Requirement", "Outcome", "Reason"]
        rows = [header]
        for r in rule_results:
            outcome = r.effective_outcome
            color = _OUTCOME_COLORS.get(outcome, colors.black)
            outcome_cell = Paragraph(f'<font color="{color.hexval()}"><b>{outcome}</b></font>', styles["Body"])
            override_note = " (officer override)" if r.override_outcome else ""
            rows.append([
                Paragraph(r.category.replace("_", " "), styles["Body"]),
                Paragraph(r.label + override_note, styles["Body"]),
                outcome_cell,
                Paragraph(r.reason or "", styles["Body"]),
            ])
        rule_table = Table(rows, colWidths=[26 * mm, 48 * mm, 24 * mm, 67 * mm], repeatRows=1)
        rule_table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f0f0")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#dddddd")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(rule_table)

        if recommendation is not None:
            story.append(Paragraph("AI-suggested next step (recommendation only)", styles["SectionHeading"]))
            story.append(Paragraph(
                f"<b>{recommendation.ai_suggested_decision.replace('_', ' ').title()}</b> "
                f"&middot; {round(float(recommendation.confidence) * 100)}% confidence "
                f"&middot; generated via {recommendation.generation_mode}",
                styles["Body"],
            ))
            story.append(Spacer(1, 4))
            story.append(Paragraph(recommendation.summary, styles["Body"]))
            story.append(Spacer(1, 4))
            story.append(Paragraph(
                "This is a recommendation only. The qualification or disqualification decision "
                "rests with the Procurement Officer.", styles["Meta"],
            ))

    story.append(Paragraph("Officer decision", styles["SectionHeading"]))
    if bid.decision:
        story.append(Paragraph(
            f"<b>{bid.decision.replace('_', ' ').title()}</b> -- recorded "
            f"{bid.decided_at.strftime('%d %b %Y, %H:%M UTC') if bid.decided_at else ''}",
            styles["Body"],
        ))
        story.append(Paragraph(bid.decision_reason or "", styles["Body"]))
    else:
        story.append(Paragraph("No decision has been recorded for this bid yet.", styles["Body"]))

    story.append(Spacer(1, 16))
    story.append(Paragraph(
        "Government portal responses in this prototype are simulated. No live connection is made "
        "to any government system. Document extraction and AI-generated content are decision-support "
        "only and do not replace the Procurement Officer's own review. Prototype developed for Smart "
        "India Hackathon 2026 -- not an official Government of India system.",
        styles["Disclaimer"],
    ))

    doc.build(story)
    return buf.getvalue()
