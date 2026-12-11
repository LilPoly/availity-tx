from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from availity_tx.schemas.claim_status_request import ClaimStatusRequest
from availity_tx.schemas.eligibility_request import EligibilityRequest
from availity_tx.schemas.member import Member
from availity_tx.services.claim_status_service import ClaimStatusService
from availity_tx.services.eligibility_service import EligibilityService

MEMBER = Member(
    first_name="Jane",
    last_name="Testperson",
    member_id="MEM123456",
    birth_date=date(1980, 2, 3),
    payer_id="PAYER1",
    provider_npi="1234567893",
    provider_last_name="PROVIDER",
    provider_user_id="provider-user-1",
    patient_gender="M",
    patient_state="FL",
)


def test_eligibility_payload_uses_documented_fields():
    service = object.__new__(EligibilityService)
    payload = service._build_payload(
        EligibilityRequest(member=MEMBER, as_of_date=date(2024, 1, 1))
    )
    assert payload["serviceType[]"] == "30"
    assert payload["providerLastName"] == "PROVIDER"
    assert payload["subscriberRelationship"] == "18"
    assert payload["asOfDate"] == "2024-01-01"
    assert payload["patientGender"] == "M"
    assert payload["patientState"] == "FL"
    assert payload["providerUserId"] == "provider-user-1"


def test_eligibility_payload_includes_optional_portal_fields():
    service = object.__new__(EligibilityService)
    payload = service._build_payload(
        EligibilityRequest(
            member=MEMBER,
            submitter_id="SUBMITTER1",
            requested_patient_search_option="memberId,patientBirthDate,patientState",
        )
    )
    assert payload["submitterId"] == "SUBMITTER1"
    assert payload["requestedPatientSearchOption"] == "memberId,patientBirthDate,patientState"


def test_claim_status_payload_uses_dotted_query_fields():
    service = object.__new__(ClaimStatusService)
    payload = service._build_payload(
        ClaimStatusRequest(
            member=MEMBER,
            claim_amount=Decimal("100.00"),
            service_start_date=date(2024, 1, 1),
            service_end_date=date(2024, 1, 2),
            claim_number="CLAIM1",
        )
    )
    assert payload["payer.id"] == "PAYER1"
    assert payload["providers.npi"] == "1234567893"
    assert payload["providers.lastName"] == "PROVIDER"
    assert payload["subscriber.memberId"] == "MEM123456"
    assert payload["claimNumber"] == "CLAIM1"


def test_member_rejects_malformed_provider_npi():
    with pytest.raises(ValidationError):
        Member(
            first_name="Jane",
            last_name="Testperson",
            member_id="MEM123456",
            birth_date=date(1980, 2, 3),
            payer_id="PAYER1",
            provider_npi="123",
        )
