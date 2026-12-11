import json
import time
from datetime import date
from decimal import Decimal

from availity_tx.enums.transaction_type import TransactionType
from availity_tx.parsers.claim_status_parser import ClaimStatusParser
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.schemas.claim_status_request import ClaimStatusRequest
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.schemas.member import Member
from availity_tx.services.claim_status_service import ClaimStatusService
from tests.fakes import FakeAvailityClient


def _request() -> ClaimStatusRequest:
    return ClaimStatusRequest(
        member=Member(
            first_name="Jane",
            last_name="Testperson",
            member_id="MEM123456",
            birth_date=date(1980, 2, 3),
            payer_id="PAYER1",
            provider_npi="1234567893",
        ),
        claim_amount=Decimal("100.00"),
        service_start_date=date(2024, 1, 1),
        service_end_date=date(2024, 1, 2),
    )


def _service(client, repository, masker) -> ClaimStatusService:
    return ClaimStatusService(
        client=client,
        parser=ClaimStatusParser(),
        repository=repository,
        endpoint=Endpoint(
            path="/availity/v1/claim-statuses",
            method_override="GET",
            query_params=True,
        ),
        run_by="alice",
        masker=masker,
        poll_attempts=3,
        poll_delay_seconds=0,
    )


def test_completed_claim_fetches_details_by_response_id(repository, masker):
    initial_body = json.dumps(
        {
            "claimStatuses": [
                {
                    "id": "response-123",
                    "status": "Complete",
                    "statusCode": "4",
                    "claimAmount": "1568.34",
                }
            ]
        }
    )
    details_body = json.dumps(
        {
            "status": "Complete",
            "statusCode": "4",
            "claimStatuses": [
                {
                    "statusDetails": [
                        {
                            "category": "Finalized",
                            "categoryCode": "F0",
                            "status": "Awaiting next periodic adjudication cycle",
                            "statusCode": "38",
                            "claimAmount": "1568.34",
                            "paymentAmount": "0",
                        }
                    ]
                }
            ],
        }
    )
    client = FakeAvailityClient(
        response=ApiResponse(status_code=200, body=initial_body),
        get_response=ApiResponse(status_code=200, body=details_body),
    )

    result = _service(client, repository, masker).execute(_request())

    saved = repository.get(result.record_id)
    assert result.success
    assert result.summary.status == "Awaiting next periodic adjudication cycle"
    assert (result.summary.top_status, result.summary.top_status_code) == ("Complete", "4")
    assert (result.summary.category_code, result.summary.status_code) == ("F0", "38")
    assert (result.summary.claim_amount, result.summary.payment_amount) == ("1568.34", "0")
    assert client.get_paths == ["/availity/v1/claim-statuses/response-123"]
    assert saved.transaction_type == TransactionType.CLAIM_STATUS
    assert saved.raw_response == details_body


def test_empty_accepted_response_stays_in_progress_without_get(repository, masker):
    body = json.dumps({"claimStatuses": []})
    client = FakeAvailityClient(response=ApiResponse(status_code=202, body=body))

    result = _service(client, repository, masker).execute(_request())

    assert result.success
    assert result.http_status == 202
    assert result.summary.status is None
    assert result.summary.state == "in_progress"
    assert client.get_paths == []


def test_claim_status_polls_until_complete(repository, masker, monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda _: None)
    initial_body = json.dumps(
        {"claimStatuses": [{"id": "response-pending", "statusCode": "0"}]}
    )
    pending_body = json.dumps(
        {"claimStatuses": [{"status": "In Progress", "statusCode": "0"}]}
    )
    complete_body = json.dumps(
        {
            "status": "Complete",
            "statusCode": "4",
            "claimStatuses": [
                {
                    "statusDetails": [
                        {
                            "category": "Finalized",
                            "categoryCode": "F0",
                            "status": "Processed",
                            "statusCode": "107",
                            "claimAmount": "100.00",
                            "paymentAmount": "80.00",
                        }
                    ]
                }
            ],
        }
    )
    client = FakeAvailityClient(
        response=ApiResponse(status_code=202, body=initial_body),
        get_responses=[
            ApiResponse(status_code=202, body=pending_body),
            ApiResponse(status_code=200, body=complete_body),
        ],
    )

    result = _service(client, repository, masker).execute(_request())

    assert result.success
    assert result.summary.state == "complete"
    assert result.summary.status == "Processed"
    assert len(client.get_paths) == 2


def test_claim_status_remains_pending_after_max_poll_attempts(repository, masker, monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda _: None)
    initial_body = json.dumps(
        {"claimStatuses": [{"id": "response-pending", "statusCode": "0"}]}
    )
    pending_body = json.dumps(
        {"claimStatuses": [{"status": "In Progress", "statusCode": "0"}]}
    )
    client = FakeAvailityClient(
        response=ApiResponse(status_code=202, body=initial_body),
        get_responses=[
            ApiResponse(status_code=202, body=pending_body),
            ApiResponse(status_code=202, body=pending_body),
            ApiResponse(status_code=202, body=pending_body),
        ],
    )

    result = _service(client, repository, masker).execute(_request())

    assert result.success
    assert result.http_status == 202
    assert result.summary.state == "in_progress"
    assert result.summary.top_status == "In Progress"
    assert len(client.get_paths) == 3
