"""
Synthetic demo data.

EVERY identifier below is fabricated. PANs, GSTINs, Udyam numbers and CINs are
generated to be *format-valid* (correct shape, correct GSTIN checksum) so that
the validators exercise their real code paths, but the entity names and number
series are invented and do not correspond to any real firm. Do not treat any
value here as a real registration.

Four bidder archetypes are represented, two firms each:
  * clean        - everything in order
  * borderline   - expiring GST filing and a turnover shortfall
  * mismatch     - the name on the PAN differs from the name on the Udyam record
  * critical     - active debarment, and a certificate whose portal record does
                   not exist (the "forged-looking" case)
"""

from __future__ import annotations

from datetime import date

from app.models.enums import ComplianceCategory
from app.services.validators import gstin_checksum

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_gstin(state_code: str, pan: str, entity_no: str = "1") -> str:
    """Assemble a checksum-correct GSTIN around a given PAN."""
    base = f"{state_code}{pan}{entity_no}Z"
    return base + gstin_checksum(base)


STATE_TN = "33"   # Tamil Nadu
STATE_MH = "27"   # Maharashtra

# ---------------------------------------------------------------------------
# Demo users
# ---------------------------------------------------------------------------

USERS = [
    {
        "email": "officer@demo.codestrix.in",
        "full_name": "R. Meenakshi Sundaram",
        "designation": "Deputy Manager (Materials)",
        "organisation": "Chennai Petroleum Corporation Limited",
        "role": "officer",
    },
    {
        "email": "admin@demo.codestrix.in",
        "full_name": "S. Anand Krishnan",
        "designation": "Senior Manager (Systems)",
        "organisation": "Chennai Petroleum Corporation Limited",
        "role": "admin",
    },
    {
        "email": "viewer@demo.codestrix.in",
        "full_name": "P. Lakshmi Narayanan",
        "designation": "Internal Audit",
        "organisation": "Chennai Petroleum Corporation Limited",
        "role": "viewer",
    },
]

# ---------------------------------------------------------------------------
# Tenders
# ---------------------------------------------------------------------------
# Requirement dicts carry the rule_key that the Phase 3 rules engine will
# evaluate, plus the parameters that rule needs.

TENDERS = [
    {
        "reference_no": "CPCL/2026/EQ/0417",
        "title": "Supply of Stainless Steel Shell and Tube Heat Exchangers for CDU-III",
        "category": "goods",
        "description": (
            "Design, manufacture, testing and supply of three (3) shell and tube heat "
            "exchangers conforming to TEMA Class R and IS 4503, for the Crude Distillation "
            "Unit III revamp. Public Procurement (Preference to Make in India) Order applies."
        ),
        "estimated_value_inr": 22500000.00,
        "emd_amount_inr": 450000.00,
        "local_content_threshold_pct": 50.00,
        "msme_reserved": False,
        "published_on": date(2026, 7, 14),
        "bid_due_on": date(2026, 8, 18),
        "requirements": [
            {
                "rule_key": "gst.registration_active",
                "category": ComplianceCategory.STATUTORY,
                "label": "GST registration active on the bid due date",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "gst.returns_filed",
                "category": ComplianceCategory.STATUTORY,
                "label": "GSTR-3B filed for the last six tax periods",
                "parameters": {"periods": 6},
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "pan.valid_and_linked",
                "category": ComplianceCategory.STATUTORY,
                "label": "PAN valid and consistent with the GSTIN",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "itr.filed_recent",
                "category": ComplianceCategory.STATUTORY,
                "label": "Income tax returns filed for the last three assessment years",
                "parameters": {"years": 3},
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "mca.company_active",
                "category": ComplianceCategory.STATUTORY,
                "label": "Company status 'Active' on MCA21",
                "is_mandatory": False, "weight": 1.5,
            },
            {
                "rule_key": "pq.average_turnover",
                "category": ComplianceCategory.TENDER_PQ,
                "label": "Average annual turnover of at least Rs. 6.75 crore over FY 2022-23 to FY 2024-25",
                "parameters": {"min_average_turnover_inr": 67500000, "years": 3},
                "is_mandatory": True, "weight": 4.0,
            },
            {
                "rule_key": "pq.past_experience",
                "category": ComplianceCategory.TENDER_PQ,
                "label": "At least one similar supply order of Rs. 90 lakh or above executed in the last seven years",
                "parameters": {"min_order_value_inr": 9000000, "lookback_years": 7, "min_orders": 1},
                "is_mandatory": True, "weight": 4.0,
            },
            {
                "rule_key": "pq.solvency",
                "category": ComplianceCategory.TENDER_PQ,
                "label": "Banker's solvency certificate of Rs. 90 lakh, issued within the last 12 months",
                "parameters": {"min_solvency_inr": 9000000, "max_age_months": 12},
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "tech.bis_certification",
                "category": ComplianceCategory.TECHNICAL,
                "label": "Valid BIS licence for the offered pressure-vessel grade material",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "tech.test_report_nabl",
                "category": ComplianceCategory.TECHNICAL,
                "label": "Material test certificate from an NABL-accredited laboratory",
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "mii.local_content",
                "category": ComplianceCategory.TECHNICAL,
                "label": "Local content declaration of at least 50% under the Make in India Order",
                "parameters": {"min_local_content_pct": 50},
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "emd.paid_or_exempt",
                "category": ComplianceCategory.FINANCIAL_INSTRUMENT,
                "label": "EMD of Rs. 4,50,000 furnished, or a valid MSME/NSIC exemption claimed",
                "parameters": {"emd_amount_inr": 450000},
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "integrity.not_debarred",
                "category": ComplianceCategory.INTEGRITY,
                "label": "Not debarred or blacklisted by any procuring entity",
                "is_mandatory": True, "weight": 5.0, "hard_fail": True,
            },
        ],
    },
    {
        "reference_no": "CPCL/2026/SV/0288",
        "title": "Comprehensive Housekeeping and Manpower Services for Refinery Administrative Blocks",
        "category": "services",
        "description": (
            "Two-year contract for housekeeping, gardening and allied manpower services. "
            "Contractor must be registered under EPF and ESI Acts and remain compliant "
            "throughout the contract period."
        ),
        "estimated_value_inr": 18000000.00,
        "emd_amount_inr": 360000.00,
        "local_content_threshold_pct": None,
        "msme_reserved": False,
        "published_on": date(2026, 7, 22),
        "bid_due_on": date(2026, 8, 25),
        "requirements": [
            {
                "rule_key": "gst.registration_active",
                "category": ComplianceCategory.STATUTORY,
                "label": "GST registration active on the bid due date",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "gst.returns_filed",
                "category": ComplianceCategory.STATUTORY,
                "label": "GSTR-3B filed for the last six tax periods",
                "parameters": {"periods": 6},
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "pan.valid_and_linked",
                "category": ComplianceCategory.STATUTORY,
                "label": "PAN valid and consistent with the GSTIN",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "epfo.registration_active",
                "category": ComplianceCategory.STATUTORY,
                "label": "EPFO establishment code active with contributions filed for the last six months",
                "parameters": {"months": 6},
                "is_mandatory": True, "weight": 4.0,
            },
            {
                "rule_key": "esic.registration_active",
                "category": ComplianceCategory.STATUTORY,
                "label": "ESIC registration active for the deployed manpower",
                "is_mandatory": True, "weight": 4.0,
            },
            {
                "rule_key": "pq.average_turnover",
                "category": ComplianceCategory.TENDER_PQ,
                "label": "Average annual turnover of at least Rs. 5.40 crore over the last three financial years",
                "parameters": {"min_average_turnover_inr": 54000000, "years": 3},
                "is_mandatory": True, "weight": 4.0,
            },
            {
                "rule_key": "pq.past_experience",
                "category": ComplianceCategory.TENDER_PQ,
                "label": "At least two similar service contracts of Rs. 72 lakh or above in the last seven years",
                "parameters": {"min_order_value_inr": 7200000, "lookback_years": 7, "min_orders": 2},
                "is_mandatory": True, "weight": 4.0,
            },
            {
                "rule_key": "emd.paid_or_exempt",
                "category": ComplianceCategory.FINANCIAL_INSTRUMENT,
                "label": "EMD of Rs. 3,60,000 furnished, or a valid MSME/NSIC exemption claimed",
                "parameters": {"emd_amount_inr": 360000},
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "integrity.not_debarred",
                "category": ComplianceCategory.INTEGRITY,
                "label": "Not debarred or blacklisted by any procuring entity",
                "is_mandatory": True, "weight": 5.0, "hard_fail": True,
            },
        ],
    },
    {
        "reference_no": "CPCL/2026/MS/0133",
        "title": "Supply of Industrial Safety Gloves and Personal Protective Equipment",
        "category": "goods",
        "description": (
            "Annual rate contract for industrial safety gloves, face shields and flame-retardant "
            "coveralls. Procurement reserved for Micro and Small Enterprises under the Public "
            "Procurement Policy for MSEs, 2012."
        ),
        "estimated_value_inr": 2400000.00,
        "emd_amount_inr": 48000.00,
        "local_content_threshold_pct": 50.00,
        "msme_reserved": True,
        "published_on": date(2026, 8, 3),
        "bid_due_on": date(2026, 8, 31),
        "requirements": [
            {
                "rule_key": "udyam.registration_valid",
                "category": ComplianceCategory.STATUTORY,
                "label": "Valid Udyam registration in the Micro or Small category",
                "parameters": {"allowed_categories": ["micro", "small"]},
                "is_mandatory": True, "weight": 5.0, "hard_fail": True,
            },
            {
                "rule_key": "udyam.name_matches_pan",
                "category": ComplianceCategory.STATUTORY,
                "label": "Enterprise name on the Udyam record matches the name on the PAN",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "gst.registration_active",
                "category": ComplianceCategory.STATUTORY,
                "label": "GST registration active on the bid due date",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "pan.valid_and_linked",
                "category": ComplianceCategory.STATUTORY,
                "label": "PAN valid and consistent with the GSTIN",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "tech.bis_certification",
                "category": ComplianceCategory.TECHNICAL,
                "label": "BIS licence for IS 4770 / IS 15298 as applicable to the offered items",
                "is_mandatory": True, "weight": 3.0,
            },
            {
                "rule_key": "mii.local_content",
                "category": ComplianceCategory.TECHNICAL,
                "label": "Local content declaration of at least 50% under the Make in India Order",
                "parameters": {"min_local_content_pct": 50},
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "emd.paid_or_exempt",
                "category": ComplianceCategory.FINANCIAL_INSTRUMENT,
                "label": "EMD of Rs. 48,000 furnished, or MSE exemption claimed with valid Udyam registration",
                "parameters": {"emd_amount_inr": 48000},
                "is_mandatory": True, "weight": 2.0,
            },
            {
                "rule_key": "integrity.not_debarred",
                "category": ComplianceCategory.INTEGRITY,
                "label": "Not debarred or blacklisted by any procuring entity",
                "is_mandatory": True, "weight": 5.0, "hard_fail": True,
            },
        ],
    },
]


# ---------------------------------------------------------------------------
# Bidders
# ---------------------------------------------------------------------------
# "archetype" drives what the Phase 2/3 mock portal fixtures will return for
# this firm, and what the golden-file tests assert. It is demo scaffolding, not
# a production concept -- real bidders obviously carry no such label.

BIDDERS = [
    # ---------------------------- clean ----------------------------------
    {
        "archetype": "clean",
        "legal_name": "Kaveri Process Equipments Private Limited",
        "trade_name": "Kaveri Process Equipments",
        "constitution": "private_limited",
        "pan": "AAFCK1234M",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-19-0034821",
        "cin": "U29100TN2015PTC101234",
        "epfo_code": "TNMAS0041872000",
        "esic_code": "51000418720000101",
        "nsic_reg_no": None,
        "startup_india_no": None,
        "is_msme": True,
        "msme_category": "small",
        "registered_address": "Plot 42, SIDCO Industrial Estate, Ambattur, Chennai 600098",
        "state": "Tamil Nadu",
        "contact_email": "tenders@kaveriprocess.example",
        "contact_phone": "+91-44-2625-0000",
        "notes": "All statutory registrations current; turnover and experience comfortably above threshold.",
    },
    {
        "archetype": "clean",
        "legal_name": "Nilgiri Industrial Services LLP",
        "trade_name": "Nilgiri Industrial Services",
        "constitution": "llp",
        "pan": "AAFFN5678K",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-05-0011903",
        "cin": None,
        "epfo_code": "TNMAS0052914000",
        "esic_code": "51000529140000102",
        "nsic_reg_no": None,
        "startup_india_no": None,
        "is_msme": True,
        "msme_category": "small",
        "registered_address": "18/3, Second Main Road, Manali New Town, Chennai 600103",
        "state": "Tamil Nadu",
        "contact_email": "contracts@nilgiriservices.example",
        "contact_phone": "+91-44-2594-0000",
        "notes": "Services bidder with clean EPFO and ESIC contribution history.",
    },
    # -------------------------- borderline --------------------------------
    {
        "archetype": "borderline",
        "legal_name": "Vaigai Fabricators Private Limited",
        "trade_name": "Vaigai Fabricators",
        "constitution": "private_limited",
        "pan": "AACCV9012L",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-11-0067452",
        "cin": "U28110TN2018PTC120987",
        "epfo_code": "TNMAS0063118000",
        "esic_code": "51000631180000103",
        "nsic_reg_no": None,
        "startup_india_no": None,
        "is_msme": True,
        "msme_category": "small",
        "registered_address": "SF No. 118/2, Kappalur Industrial Estate, Madurai 625008",
        "state": "Tamil Nadu",
        "contact_email": "bids@vaigaifab.example",
        "contact_phone": "+91-452-248-0000",
        "notes": "GSTR-3B for the two most recent periods not yet filed; average turnover about 8% short of the PQ threshold.",
    },
    {
        "archetype": "borderline",
        "legal_name": "Adyar Engineering Works",
        "trade_name": "Adyar Engineering Works",
        "constitution": "proprietorship",
        "pan": "AKPPA3456R",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-02-0089114",
        "cin": None,
        "epfo_code": None,
        "esic_code": None,
        "nsic_reg_no": "NSIC/SP/TN/2024/00417",
        "startup_india_no": None,
        "is_msme": True,
        "msme_category": "micro",
        "registered_address": "9, Thiruvalluvar Salai, Perungudi, Chennai 600096",
        "state": "Tamil Nadu",
        "contact_email": "adyarengg@example.in",
        "contact_phone": "+91-44-2496-0000",
        "notes": "Solvency certificate is 15 months old; claims EMD exemption via NSIC registration that expires before the bid due date.",
    },
    # --------------------------- mismatch ---------------------------------
    {
        "archetype": "mismatch",
        "legal_name": "Thamirabarani Valves Private Limited",
        "trade_name": "Thamirabarani Valves",
        "constitution": "private_limited",
        "pan": "AADCT7890P",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-27-0045660",
        "cin": "U29120TN2019PTC131456",
        "epfo_code": "TNMAS0071245000",
        "esic_code": "51000712450000104",
        "nsic_reg_no": None,
        "startup_india_no": None,
        "is_msme": True,
        "msme_category": "small",
        "registered_address": "Survey No. 44, Gangaikondan SIPCOT, Tirunelveli 627352",
        "state": "Tamil Nadu",
        "contact_email": "tender@thamiravalves.example",
        "contact_phone": "+91-462-250-0000",
        "notes": "Udyam record is in the former trading name 'Thamirabarani Valves & Controls'; PAN record carries the post-conversion name. Genuine, but requires clarification.",
    },
    {
        "archetype": "mismatch",
        "legal_name": "Palar Instrumentation Solutions",
        "trade_name": "Palar Instrumentation",
        "constitution": "partnership",
        "pan": "AAGFP2468N",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-08-0072318",
        "cin": None,
        "epfo_code": "TNVLR0083377000",
        "esic_code": None,
        "nsic_reg_no": None,
        "startup_india_no": "DIPP198472",
        "is_msme": True,
        "msme_category": "micro",
        "registered_address": "3/210, Ranipet Industrial Area, Ranipet 632403",
        "state": "Tamil Nadu",
        "contact_email": "info@palarinstruments.example",
        "contact_phone": "+91-4172-27-0000",
        "notes": "Registered address on the GST record differs from the address on the submitted work orders; ESIC applicability not declared.",
    },
    # --------------------------- critical ---------------------------------
    {
        "archetype": "critical",
        "legal_name": "Coromandel Heavy Fabrication Private Limited",
        "trade_name": "Coromandel Heavy Fabrication",
        "constitution": "private_limited",
        "pan": "AAECC1357Q",
        "state_code": STATE_TN,
        "udyam_number": "UDYAM-TN-14-0021009",
        "cin": "U28920TN2013PTC094521",
        "epfo_code": "TNMAS0029045000",
        "esic_code": "51000290450000105",
        "nsic_reg_no": None,
        "startup_india_no": None,
        "is_msme": False,
        "msme_category": None,
        "registered_address": "Plot C-7, Cuddalore SIPCOT Industrial Park, Cuddalore 607005",
        "state": "Tamil Nadu",
        "contact_email": "bids@coromandelheavy.example",
        "contact_phone": "+91-4142-23-0000",
        "notes": "ACTIVE DEBARMENT recorded by another CPSE until March 2027. Hard fail regardless of any other score.",
    },
    {
        "archetype": "critical",
        "legal_name": "Sethu Techno Traders",
        "trade_name": "Sethu Techno Traders",
        "constitution": "proprietorship",
        "pan": "AJTPS8024B",
        "state_code": STATE_MH,
        "udyam_number": "UDYAM-MH-33-0015577",
        "cin": None,
        "epfo_code": None,
        "esic_code": None,
        "nsic_reg_no": None,
        "startup_india_no": None,
        "is_msme": True,
        "msme_category": "micro",
        "registered_address": "Shop 14, MIDC Phase II, Dombivli East, Thane 421204",
        "state": "Maharashtra",
        "contact_email": "sethutechno@example.in",
        "contact_phone": "+91-251-243-0000",
        "notes": "Submitted BIS licence number does not exist in the BIS record; GST registration was cancelled two months before the bid due date.",
    },
]

# Fill in a checksum-correct GSTIN for every bidder from its PAN + state.
for _b in BIDDERS:
    _b["gstin"] = make_gstin(_b["state_code"], _b["pan"])


# ---------------------------------------------------------------------------
# Bids -- which firm bid on which tender
# ---------------------------------------------------------------------------
# Tender 0 (heat exchangers) draws the heavyweight bidders; tender 1 (services)
# the ones with EPFO/ESIC exposure; tender 2 (MSE-reserved PPE) the micro firms.

BIDS = [
    # CPCL/2026/EQ/0417 -- heat exchangers
    {"tender": "CPCL/2026/EQ/0417", "bidder": "Kaveri Process Equipments Private Limited",
     "bid_reference": "BID/EQ0417/001", "stage": "officer_review"},
    {"tender": "CPCL/2026/EQ/0417", "bidder": "Vaigai Fabricators Private Limited",
     "bid_reference": "BID/EQ0417/002", "stage": "officer_review"},
    {"tender": "CPCL/2026/EQ/0417", "bidder": "Thamirabarani Valves Private Limited",
     "bid_reference": "BID/EQ0417/003", "stage": "officer_review"},
    {"tender": "CPCL/2026/EQ/0417", "bidder": "Coromandel Heavy Fabrication Private Limited",
     "bid_reference": "BID/EQ0417/004", "stage": "officer_review"},

    # CPCL/2026/SV/0288 -- housekeeping and manpower services
    {"tender": "CPCL/2026/SV/0288", "bidder": "Nilgiri Industrial Services LLP",
     "bid_reference": "BID/SV0288/001", "stage": "officer_review"},
    {"tender": "CPCL/2026/SV/0288", "bidder": "Palar Instrumentation Solutions",
     "bid_reference": "BID/SV0288/002", "stage": "rules_evaluation"},

    # CPCL/2026/MS/0133 -- MSE-reserved PPE
    {"tender": "CPCL/2026/MS/0133", "bidder": "Adyar Engineering Works",
     "bid_reference": "BID/MS0133/001", "stage": "officer_review"},
    {"tender": "CPCL/2026/MS/0133", "bidder": "Sethu Techno Traders",
     "bid_reference": "BID/MS0133/002", "stage": "bid_intake"},
]
