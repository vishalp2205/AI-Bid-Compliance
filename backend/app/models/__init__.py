"""
Importing this package imports every model, which is what Alembic's
autogenerate and Base.metadata.create_all() both need.
"""

from app.db.base import Base  # noqa: F401
from app.models.audit import AuditEvent, ClarificationRequest  # noqa: F401
from app.models.bid import Bid, Score  # noqa: F401
from app.models.bidder import Bidder  # noqa: F401
from app.models.document import BidDocument, ExtractedField  # noqa: F401
from app.models.recommendation import AiRecommendation  # noqa: F401
from app.models.tender import Tender, TenderRequirement  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.verification import PortalVerification, RuleResult  # noqa: F401

__all__ = [
    "AiRecommendation",
    "Base",
    "AuditEvent",
    "Bid",
    "BidDocument",
    "Bidder",
    "ClarificationRequest",
    "ExtractedField",
    "PortalVerification",
    "RuleResult",
    "Score",
    "Tender",
    "TenderRequirement",
    "User",
]
