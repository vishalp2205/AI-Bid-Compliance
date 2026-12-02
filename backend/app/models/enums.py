"""
Every controlled vocabulary in the system, in one place.

These are stored in the database as plain strings (not native PG enums) so a
new value can be added in a code release without a migration. The trade-off is
that the application, not the database, enforces validity -- acceptable here
because all writes go through Pydantic schemas.
"""

from __future__ import annotations

from enum import Enum


# ruff: the 3.11 built-in enum.StrEnum would be simpler, but this backport
# keeps the code runnable on Python 3.10 as well. See pyproject.toml.
class StrEnum(str, Enum):
    """
    Minimal backport of Python 3.11's enum.StrEnum.

    Subclassing ``str`` means a member can be used anywhere a string is
    expected -- including as a SQLAlchemy column value -- and ``__str__``
    returns the plain value rather than "ClassName.MEMBER".
    """

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)


class UserRole(StrEnum):
    OFFICER = "officer"   # can verify, override and decide
    ADMIN = "admin"       # everything an officer can do, plus rules/user admin
    VIEWER = "viewer"     # read-only; cannot override or decide


class BidStage(StrEnum):
    """The 8-stage state machine. Order matters -- see STAGE_ORDER below."""

    TENDER_INGESTION = "tender_ingestion"
    BID_INTAKE = "bid_intake"
    EXTRACTION = "extraction"
    PORTAL_VERIFICATION = "portal_verification"
    RULES_EVALUATION = "rules_evaluation"
    SCORING = "scoring"
    OFFICER_REVIEW = "officer_review"
    DECIDED = "decided"


STAGE_ORDER: list[BidStage] = [
    BidStage.TENDER_INGESTION,
    BidStage.BID_INTAKE,
    BidStage.EXTRACTION,
    BidStage.PORTAL_VERIFICATION,
    BidStage.RULES_EVALUATION,
    BidStage.SCORING,
    BidStage.OFFICER_REVIEW,
    BidStage.DECIDED,
]


def stage_index(stage: BidStage | str) -> int:
    """Position of a stage in the pipeline; used to drive the UI stepper."""
    return STAGE_ORDER.index(BidStage(stage))


class RuleOutcome(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARN = "WARN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ComplianceCategory(StrEnum):
    """The five weighted sub-scores that make up the overall compliance score."""

    STATUTORY = "statutory"                  # GST, PAN/ITR, Udyam, EPFO, ESIC, MCA21
    TENDER_PQ = "tender_pq"                  # turnover, past experience, solvency
    TECHNICAL = "technical"                  # datasheets, BIS/NABL test reports
    FINANCIAL_INSTRUMENT = "financial_instrument"  # EMD or a valid exemption
    INTEGRITY = "integrity"                  # debarment / blacklisting


class DocumentType(StrEnum):
    """Recognised bidder document classes. UNKNOWN routes to manual tagging."""

    UDYAM_CERTIFICATE = "udyam_certificate"
    GST_REGISTRATION = "gst_registration"
    GST_RETURN = "gst_return"
    PAN_CARD = "pan_card"
    INCOME_TAX_RETURN = "income_tax_return"
    INCORPORATION_CERTIFICATE = "incorporation_certificate"
    EPFO_CERTIFICATE = "epfo_certificate"
    ESIC_CERTIFICATE = "esic_certificate"
    STARTUP_INDIA_CERTIFICATE = "startup_india_certificate"
    NSIC_CERTIFICATE = "nsic_certificate"
    OEM_AUTHORIZATION = "oem_authorization"
    BIS_CERTIFICATE = "bis_certificate"
    TEST_REPORT = "test_report"
    LOCAL_CONTENT_DECLARATION = "local_content_declaration"
    BALANCE_SHEET = "balance_sheet"
    SOLVENCY_CERTIFICATE = "solvency_certificate"
    WORK_ORDER = "work_order"
    COMPLETION_CERTIFICATE = "completion_certificate"
    EMD_INSTRUMENT = "emd_instrument"
    EMD_EXEMPTION_PROOF = "emd_exemption_proof"
    DECLARATION_NON_BLACKLISTING = "declaration_non_blacklisting"
    TENDER_DOCUMENT = "tender_document"
    OTHER = "other"
    UNKNOWN = "unknown"


class PortalSource(StrEnum):
    """One value per adapter in the Portal Adapter Layer."""

    UDYAM = "udyam"
    GSTN = "gstn"
    PAN = "pan"
    MCA21 = "mca21"
    EPFO = "epfo"
    ESIC = "esic"
    STARTUP_INDIA = "startup_india"
    NSIC = "nsic"
    DIGILOCKER = "digilocker"
    BIS = "bis"
    MAKE_IN_INDIA = "make_in_india"
    DEBARMENT = "debarment"


class PortalStatus(StrEnum):
    """Status vocabulary shared by the API and the UI chips."""

    VERIFIED = "verified"
    NOT_VERIFIED = "not_verified"
    MISMATCH = "mismatch"
    EXPIRED = "expired"
    MISSING = "missing"
    NOT_APPLICABLE = "not_applicable"
    NEEDS_REVIEW = "needs_review"
    PORTAL_UNAVAILABLE = "portal_unavailable"


class DataSourceMode(StrEnum):
    SIMULATED = "SIMULATED"
    SANDBOX = "SANDBOX"
    LIVE = "LIVE"


class DecisionType(StrEnum):
    QUALIFY = "qualify"
    DISQUALIFY = "disqualify"
    SEEK_CLARIFICATION = "seek_clarification"


class ClarificationStatus(StrEnum):
    DRAFT = "draft"
    SENT = "sent"
    RESPONDED = "responded"
    CLOSED = "closed"


class AuditAction(StrEnum):
    LOGIN = "login"
    TENDER_CREATED = "tender_created"
    TENDER_REQUIREMENT_EDITED = "tender_requirement_edited"
    TENDER_LOCKED = "tender_locked"
    BID_CREATED = "bid_created"
    DOCUMENT_UPLOADED = "document_uploaded"
    DOCUMENT_RECLASSIFIED = "document_reclassified"
    STAGE_ADVANCED = "stage_advanced"
    PORTAL_VERIFIED = "portal_verified"
    RULES_EVALUATED = "rules_evaluated"
    SCORE_COMPUTED = "score_computed"
    CHECK_OVERRIDDEN = "check_overridden"
    CLARIFICATION_DRAFTED = "clarification_drafted"
    CLARIFICATION_SENT = "clarification_sent"
    DECISION_RECORDED = "decision_recorded"
    REPORT_GENERATED = "report_generated"
    RECOMMENDATION_GENERATED = "recommendation_generated"
    CLARIFICATION_RESPONDED = "clarification_responded"
    CLARIFICATION_CLOSED = "clarification_closed"
