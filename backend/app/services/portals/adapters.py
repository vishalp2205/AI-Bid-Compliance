"""
The twelve portal adapters.

Every `_mock_verify` reads only `payload["bidder"]` (a Bidder ORM row) plus
its fixture override, exactly what a real adapter would have available from
the bidder's submitted registration numbers -- nothing here peeks at the
"archetype" label; that label exists only in fixtures.py and seeds/seed_data.py
for demo authoring, never in the verification logic itself.
"""

from __future__ import annotations

from app.models.bidder import Bidder
from app.models.enums import PortalSource, PortalStatus
from app.services.portals.base import BaseMockAdapter, VerificationResult
from app.services.portals.fixtures import fixture_for
from app.services.validators import (
    is_valid_cin,
    is_valid_gstin,
    is_valid_pan,
    is_valid_udyam,
    pan_matches_gstin,
)


def _bidder(payload: dict) -> Bidder:
    return payload["bidder"]


class UdyamAdapter(BaseMockAdapter):
    source = PortalSource.UDYAM

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.udyam_number:
            return VerificationResult(self.source, PortalStatus.NOT_APPLICABLE, None,
                                       message="No Udyam number was submitted.")
        if not is_valid_udyam(bidder.udyam_number):
            return VerificationResult(self.source, PortalStatus.NOT_VERIFIED, None,
                                       lookup_key=bidder.udyam_number,
                                       message="The Udyam number is not in a valid format.")

        fx = fixture_for(bidder.legal_name)
        registered_name = fx.udyam_registered_name or bidder.legal_name

        if fx.udyam_status == "mismatch":
            return VerificationResult(
                self.source, PortalStatus.MISMATCH, None,
                lookup_key=bidder.udyam_number, registered_name=registered_name,
                valid_from="2019-04-01", message=fx.udyam_message or "Registered name does not match.",
            )

        return VerificationResult(
            self.source, PortalStatus.VERIFIED, None,
            lookup_key=bidder.udyam_number, registered_name=registered_name,
            registered_address=bidder.registered_address, valid_from="2019-04-01",
            message="Udyam registration is active.",
        )


class GstnAdapter(BaseMockAdapter):
    source = PortalSource.GSTN

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.gstin:
            return VerificationResult(self.source, PortalStatus.NOT_APPLICABLE, None,
                                       message="No GSTIN was submitted.")
        if not is_valid_gstin(bidder.gstin):
            return VerificationResult(self.source, PortalStatus.NOT_VERIFIED, None,
                                       lookup_key=bidder.gstin,
                                       message="The GSTIN is not in a valid format (shape or checksum failed).")

        fx = fixture_for(bidder.legal_name)
        if fx.gstin_status == "expired":
            return VerificationResult(
                self.source, PortalStatus.EXPIRED, None, lookup_key=bidder.gstin,
                registered_name=bidder.legal_name, message=fx.gstin_message or "Registration is not active.",
            )

        return VerificationResult(
            self.source, PortalStatus.VERIFIED, None, lookup_key=bidder.gstin,
            registered_name=bidder.legal_name, registered_address=bidder.registered_address,
            valid_from="2017-07-01",
            message=fx.gstin_message or "GST registration is active.",
            raw_response={"returns_filed_last_6_periods": fx.gst_returns_filed_periods
                          if fx.gst_returns_filed_periods is not None else 6},
        )


class PanAdapter(BaseMockAdapter):
    source = PortalSource.PAN

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.pan:
            return VerificationResult(self.source, PortalStatus.NOT_APPLICABLE, None,
                                       message="No PAN was submitted.")
        if not is_valid_pan(bidder.pan):
            return VerificationResult(self.source, PortalStatus.NOT_VERIFIED, None,
                                       lookup_key=bidder.pan, message="The PAN is not in a valid format.")

        linked = pan_matches_gstin(bidder.pan, bidder.gstin) if bidder.gstin else True
        status = PortalStatus.VERIFIED if linked else PortalStatus.MISMATCH
        message = "PAN is valid." if linked else "This PAN is not the PAN embedded in the submitted GSTIN."
        return VerificationResult(self.source, status, None, lookup_key=bidder.pan,
                                   registered_name=bidder.legal_name, message=message)


class Mca21Adapter(BaseMockAdapter):
    source = PortalSource.MCA21

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.cin:
            return VerificationResult(
                self.source, PortalStatus.NOT_APPLICABLE, None,
                message=f"No CIN applies -- constitution is '{bidder.constitution or 'unknown'}', not a company.",
            )
        if not is_valid_cin(bidder.cin):
            return VerificationResult(self.source, PortalStatus.NOT_VERIFIED, None,
                                       lookup_key=bidder.cin, message="The CIN is not in a valid format.")
        return VerificationResult(self.source, PortalStatus.VERIFIED, None, lookup_key=bidder.cin,
                                   registered_name=bidder.legal_name, message="Company status is Active on MCA21.")


class EpfoAdapter(BaseMockAdapter):
    source = PortalSource.EPFO

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.epfo_code:
            return VerificationResult(self.source, PortalStatus.MISSING, None,
                                       message="No EPFO establishment code was submitted.")
        return VerificationResult(self.source, PortalStatus.VERIFIED, None, lookup_key=bidder.epfo_code,
                                   message="Establishment is active with contributions filed for the last 6 months.")


class EsicAdapter(BaseMockAdapter):
    source = PortalSource.ESIC

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.esic_code:
            return VerificationResult(self.source, PortalStatus.MISSING, None,
                                       message="No ESIC registration was submitted.")
        return VerificationResult(self.source, PortalStatus.VERIFIED, None, lookup_key=bidder.esic_code,
                                   message="ESIC registration is active.")


class StartupIndiaAdapter(BaseMockAdapter):
    source = PortalSource.STARTUP_INDIA

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.startup_india_no:
            return VerificationResult(self.source, PortalStatus.NOT_APPLICABLE, None,
                                       message="Bidder has not claimed Startup India recognition.")
        return VerificationResult(self.source, PortalStatus.VERIFIED, None, lookup_key=bidder.startup_india_no,
                                   message="DPIIT recognition is current.")


class NsicAdapter(BaseMockAdapter):
    source = PortalSource.NSIC

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        if not bidder.nsic_reg_no:
            return VerificationResult(self.source, PortalStatus.NOT_APPLICABLE, None,
                                       message="Bidder has not claimed NSIC registration.")

        fx = fixture_for(bidder.legal_name)
        if fx.nsic_status == "verified" and fx.nsic_message and "expire" in fx.nsic_message.lower():
            return VerificationResult(self.source, PortalStatus.EXPIRED, None, lookup_key=bidder.nsic_reg_no,
                                       message=fx.nsic_message)
        return VerificationResult(self.source, PortalStatus.VERIFIED, None, lookup_key=bidder.nsic_reg_no,
                                   message=fx.nsic_message or "NSIC registration is current.")


class DigiLockerAdapter(BaseMockAdapter):
    source = PortalSource.DIGILOCKER

    def _mock_verify(self, payload: dict) -> VerificationResult:
        # DigiLocker verifies a *document*, not a bidder record -- it confirms
        # whether an uploaded file carries an issuer's digital signature. This
        # mock has no document to inspect, so it reports what it can honestly
        # report: no issuer-signed copy was presented, only an uploaded scan.
        return VerificationResult(
            self.source, PortalStatus.NEEDS_REVIEW, None,
            message="No DigiLocker issuer-signed document was linked. The submitted copy is a plain scan.",
        )


class BisAdapter(BaseMockAdapter):
    source = PortalSource.BIS

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        fx = fixture_for(bidder.legal_name)
        if fx.bis_status == "missing":
            return VerificationResult(self.source, PortalStatus.MISSING, None,
                                       message=fx.bis_message or "No matching BIS licence was found.")
        return VerificationResult(self.source, PortalStatus.VERIFIED, None,
                                   message=fx.bis_message or "BIS licence is valid for the declared product.")


class MakeInIndiaAdapter(BaseMockAdapter):
    source = PortalSource.MAKE_IN_INDIA

    def _mock_verify(self, payload: dict) -> VerificationResult:
        # There is no government portal that verifies local-content
        # percentage -- it is a self-declaration checked against the tender's
        # threshold by the rules engine using the extracted field, not by a
        # portal lookup. Reporting that plainly here is more honest than
        # inventing a portal response for something no portal provides.
        return VerificationResult(
            self.source, PortalStatus.NOT_APPLICABLE, None,
            message="Local content is a self-declaration verified against the tender threshold by the rules engine, not a portal lookup.",
        )


class DebarmentAdapter(BaseMockAdapter):
    source = PortalSource.DEBARMENT

    def _mock_verify(self, payload: dict) -> VerificationResult:
        bidder = _bidder(payload)
        fx = fixture_for(bidder.legal_name)
        if fx.debarred:
            # PortalStatus has no dedicated "adverse record found" value, so
            # this reuses MISMATCH -- "what we found conflicts with
            # eligibility" -- and puts the specifics in `message`. The rules
            # engine treats any DebarmentAdapter status other than VERIFIED /
            # NOT_APPLICABLE as a hard fail; see services/rules (Phase 3).
            return VerificationResult(
                self.source, PortalStatus.MISMATCH, None,
                registered_name=fx.debarment_authority, valid_to=fx.debarred_until,
                message=fx.debarment_message or "An active debarment record was found.",
            )
        return VerificationResult(self.source, PortalStatus.VERIFIED, None,
                                   message="No debarment or blacklisting record found.")


ADAPTERS: dict[PortalSource, BaseMockAdapter] = {
    PortalSource.UDYAM: UdyamAdapter(),
    PortalSource.GSTN: GstnAdapter(),
    PortalSource.PAN: PanAdapter(),
    PortalSource.MCA21: Mca21Adapter(),
    PortalSource.EPFO: EpfoAdapter(),
    PortalSource.ESIC: EsicAdapter(),
    PortalSource.STARTUP_INDIA: StartupIndiaAdapter(),
    PortalSource.NSIC: NsicAdapter(),
    PortalSource.DIGILOCKER: DigiLockerAdapter(),
    PortalSource.BIS: BisAdapter(),
    PortalSource.MAKE_IN_INDIA: MakeInIndiaAdapter(),
    PortalSource.DEBARMENT: DebarmentAdapter(),
}
