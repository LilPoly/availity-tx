import json

import pytest

from availity_tx.core.exceptions import ResponseFormatError
from availity_tx.parsers.claim_status_parser import ClaimStatusParser
from availity_tx.parsers.eligibility_parser import EligibilityParser


def test_eligibility_active_plan():
    raw = json.dumps(
        {
            "plansArray": [
                {
                    "status": "Active Coverage",
                    "statusCode": "1",
                    "payer": {"name": "Test Health Plan"},
                    "eligibilityStartDate": "2024-01-01",
                    "eligibilityEndDate": "2024-12-31",
                }
            ],
            "statusCode": "4",
        }
    )
    summary = EligibilityParser().parse(raw)
    assert (summary.payer, summary.active) == ("Test Health Plan", True)
    assert (summary.plan_begin, summary.plan_end) == ("2024-01-01", "2024-12-31")


def test_sandbox_eligibility_plan_without_dates():
    raw = json.dumps(
        {
            "statusCode": "4",
            "payer": {"name": "Test Health Plan"},
            "plansArray": [{"status": "Active Coverage", "statusCode": "1"}],
        }
    )

    summary = EligibilityParser().parse(raw)

    assert (summary.payer, summary.active) == ("Test Health Plan", True)
    assert summary.plan_begin is None
    assert summary.plan_end is None


def test_eligibility_inactive_plan():
    raw = json.dumps({"plans": [{"status": "Inactive Coverage", "statusCode": "6"}], "statusCode": "4"})
    summary = EligibilityParser().parse(raw)
    assert summary.active is False
    assert summary.state == "complete"


def test_eligibility_in_progress_has_unknown_active():
    raw = json.dumps({"statusCode": "0", "claimStatuses": []})
    summary = EligibilityParser().parse(raw)
    assert summary.active is None
    assert summary.state == "in_progress"


def test_eligibility_payer_error():
    raw = json.dumps({"statusCode": "7", "payer": {"name": "Test Health Plan"}})
    summary = EligibilityParser().parse(raw)
    assert summary.state == "error"
    assert summary.active is None


def test_eligibility_summary_response_without_plans_is_unknown():
    raw = json.dumps(
        {
            "id": "coverage-123",
            "statusCode": "4",
            "payer": {"name": "Test Health Plan"},
            "subscriber": {"memberId": "MEMBER123"},
            "patient": {"firstName": "TEST", "lastName": "MEMBER"},
        }
    )
    summary = EligibilityParser().parse(raw)
    assert summary.payer == "Test Health Plan"
    assert summary.active is None
    assert summary.plan_begin is None
    assert summary.plan_end is None
    assert summary.state == "complete"


def test_claim_status():
    raw = json.dumps(
        {
            "status": "Complete",
            "statusCode": "4",
            "claimStatuses": [
                {
                    "statusDetails": [
                        {
                            "category": "Finalized",
                            "categoryCode": "F0",
                            "status": "Awaiting adjudication",
                            "statusCode": "38",
                            "claimAmount": "1568.34",
                            "paymentAmount": "0",
                        }
                    ]
                }
            ],
        }
    )
    summary = ClaimStatusParser().parse(raw)
    assert summary.status == "Awaiting adjudication"
    assert (summary.top_status, summary.top_status_code) == ("Complete", "4")
    assert (summary.category_code, summary.status_code) == ("F0", "38")
    assert (summary.claim_amount, summary.payment_amount) == ("1568.34", "0")


def test_claim_status_empty_is_in_progress():
    raw = json.dumps({"status": "In Progress", "statusCode": "0", "claimStatuses": []})
    summary = ClaimStatusParser().parse(raw)
    assert summary.status is None
    assert summary.top_status == "In Progress"
    assert summary.state == "in_progress"


def test_claim_summary_status_is_not_mistaken_for_claim_outcome():
    raw = json.dumps(
        {
            "claimStatuses": [
                {"id": "request-123", "status": "Complete", "statusCode": "4"}
            ]
        }
    )
    summary = ClaimStatusParser().parse(raw)
    assert summary.status is None
    assert summary.top_status == "Complete"
    assert summary.top_status_code == "4"
    assert summary.state == "complete"


@pytest.mark.parametrize("raw", ["not json", "[]", "{}"])
def test_claim_status_rejects_unexpected_payload(raw):
    with pytest.raises(ResponseFormatError):
        ClaimStatusParser().parse(raw)
