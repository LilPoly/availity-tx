import json
from io import StringIO

import pytest
from loguru import logger

from availity_tx.core.constants import MOCK_SCENARIO_HEADER
from availity_tx.core.exceptions import AvailityError
from availity_tx.parsers.eligibility_parser import EligibilityParser
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.services.eligibility_service import EligibilityService
from tests.fakes import FakeAvailityClient


def _service(client, repository, endpoint, masker, parser=None) -> EligibilityService:
    return EligibilityService(
        client=client,
        parser=parser or EligibilityParser(),
        repository=repository,
        endpoint=endpoint,
        run_by="alice",
        masker=masker,
        poll_attempts=3,
        poll_delay_seconds=0,
    )


def test_success_is_saved_with_audit_fields(repository, endpoint, masker, eligibility_request):
    body = json.dumps({"statusCode": "4", "plans": [{"status": "Active Coverage", "statusCode": "1", "payer": {"name": "P"}}]})
    service = _service(FakeAvailityClient(ApiResponse(status_code=200, body=body)), repository, endpoint, masker)

    result = service.execute(eligibility_request)

    saved = repository.get(result.record_id)
    assert result.success and result.summary.active
    assert (saved.success, saved.http_status, saved.run_by) == (True, 200, "alice")


def test_timeout_is_saved_as_failed_transaction(repository, endpoint, masker, eligibility_request):
    client = FakeAvailityClient(error=AvailityError("Availity request timed out"))

    result = _service(client, repository, endpoint, masker).execute(eligibility_request)

    saved = repository.get(result.record_id)
    assert not result.success
    assert (saved.success, saved.http_status) == (False, None)
    assert "timed out" in saved.error


def test_http_error_keeps_status_and_body(repository, endpoint, masker, eligibility_request):
    error = AvailityError("Availity request failed with HTTP 503", http_status=503, body="oops")

    result = _service(FakeAvailityClient(error=error), repository, endpoint, masker).execute(eligibility_request)

    saved = repository.get(result.record_id)
    assert (saved.success, saved.http_status, saved.raw_response) == (False, 503, "oops")


def test_completed_post_fetches_full_coverage_by_id(repository, endpoint, masker, eligibility_request):
    initial_body = json.dumps(
        {
            "id": "coverage-123",
            "statusCode": "4",
            "payer": {"name": "Test Health Plan", "payerId": "PAYER1"},
        }
    )
    details_body = json.dumps(
        {
            "id": "coverage-123",
            "statusCode": "4",
            "payer": {"name": "Test Health Plan", "payerId": "PAYER1"},
            "plansArray": [
                {
                    "status": "Active Coverage",
                    "statusCode": "1",
                    "eligibilityStartDate": "2024-01-01",
                    "eligibilityEndDate": "2024-12-31",
                }
            ],
        }
    )
    client = FakeAvailityClient(
        response=ApiResponse(status_code=200, body=initial_body),
        get_response=ApiResponse(status_code=200, body=details_body),
    )

    result = _service(client, repository, endpoint, masker).execute(eligibility_request)

    saved = repository.get(result.record_id)
    assert result.success
    assert result.summary.payer == "Test Health Plan"
    assert result.summary.active is True
    assert (result.summary.plan_begin, result.summary.plan_end) == ("2024-01-01", "2024-12-31")
    assert client.get_paths == ["/test/coverage-123"]
    assert saved.raw_response == details_body


def test_pending_post_without_id_stays_in_progress(repository, endpoint, masker, eligibility_request):
    body = json.dumps({"status": "In Progress", "statusCode": "0"})
    client = FakeAvailityClient(response=ApiResponse(status_code=202, body=body))

    result = _service(client, repository, endpoint, masker).execute(eligibility_request)

    assert result.success
    assert result.http_status == 202
    assert result.summary.active is None
    assert result.summary.state == "in_progress"
    assert client.get_paths == []


def test_pending_post_with_plans_still_polls(repository, endpoint, masker, eligibility_request):
    initial_body = json.dumps(
        {
            "id": "coverage-pending",
            "statusCode": "R1",
            "plansArray": [{"status": "Active Coverage", "statusCode": "1"}],
        }
    )
    details_body = json.dumps(
        {
            "id": "coverage-pending",
            "statusCode": "4",
            "payer": {"name": "Test Health Plan"},
            "plansArray": [{"status": "Active Coverage", "statusCode": "1"}],
        }
    )
    client = FakeAvailityClient(
        response=ApiResponse(status_code=200, body=initial_body),
        get_response=ApiResponse(status_code=200, body=details_body),
    )

    result = _service(
        client,
        repository,
        endpoint,
        masker,
    ).execute(eligibility_request)

    assert result.success
    assert result.summary.state == "complete"
    assert client.get_paths == ["/test/coverage-pending"]


def test_bad_request_is_saved_as_failed_transaction(repository, endpoint, masker, eligibility_request):
    body = "Free-tier API requests are confined to the predefined test requests."
    error = AvailityError("Availity request failed with HTTP 400", http_status=400, body=body)

    result = _service(
        FakeAvailityClient(error=error),
        repository,
        endpoint,
        masker,
    ).execute(eligibility_request)

    saved = repository.get(result.record_id)
    assert result.success is False
    assert result.http_status == 400
    assert "Free-tier" not in result.error
    assert (saved.success, saved.http_status, saved.raw_response) == (False, 400, body)


def test_unexpected_parser_error_is_saved_and_not_logged(repository, endpoint, masker, eligibility_request):
    class BrokenParser(EligibilityParser):
        def parse(self, _raw: str):
            raise RuntimeError("SYNTHETIC_EXCEPTION_DETAIL")

    client = FakeAvailityClient(response=ApiResponse(status_code=200, body="{}"))
    service = _service(client, repository, endpoint, masker, parser=BrokenParser())
    output = StringIO()
    sink_id = logger.add(output, format="{message}")

    try:
        result = service.execute(eligibility_request)
    finally:
        logger.remove(sink_id)

    saved = repository.get(result.record_id)
    logs = output.getvalue()
    assert result.success is False
    assert result.error == "Unexpected error while parsing"
    assert saved.error == "Unexpected error while parsing"
    assert "RuntimeError" in logs
    assert "SYNTHETIC_EXCEPTION_DETAIL" not in logs
    for phi_value in ("Jane", "Testperson", "MEM123456", "1980-02-03"):
        assert phi_value not in logs
        assert phi_value not in result.error
        assert phi_value not in saved.error


def test_unexpected_send_error_is_saved_without_exception_text(repository, endpoint, masker, eligibility_request):
    class BrokenClient(FakeAvailityClient):
        def post_form(self, _endpoint, _data):
            raise RuntimeError("SYNTHETIC_SEND_EXCEPTION_DETAIL")

    output = StringIO()
    sink_id = logger.add(output, format="{message}")
    try:
        result = _service(
            BrokenClient(),
            repository,
            endpoint,
            masker,
        ).execute(eligibility_request)
    finally:
        logger.remove(sink_id)

    saved = repository.get(result.record_id)
    assert result.success is False
    assert result.error == "Unexpected error while sending"
    assert saved.error == "Unexpected error while sending"
    assert "RuntimeError" in output.getvalue()
    assert "SYNTHETIC_SEND_EXCEPTION_DETAIL" not in output.getvalue()


def test_scenario_override_does_not_mutate_default_endpoint(repository, endpoint, masker, eligibility_request):
    endpoint = endpoint.model_copy(update={"scenario_id": "environment-default"})
    body = json.dumps(
        {
            "statusCode": "4",
            "plansArray": [{"status": "Active Coverage", "statusCode": "1"}],
        }
    )
    client = FakeAvailityClient(response=ApiResponse(status_code=200, body=body))
    service = _service(client, repository, endpoint, masker)

    service.execute(eligibility_request, scenario_id="query-override")
    assert client.last_endpoint.scenario_id == "query-override"

    service.execute(eligibility_request)
    assert client.last_endpoint.scenario_id == "environment-default"
    assert endpoint.scenario_id == "environment-default"


@pytest.mark.parametrize(
    ("scenario_override", "expected_scenario"),
    [
        ("query-override", "query-override"),
        (None, "environment-default"),
    ],
)
def test_scenario_header_is_forwarded_to_get_and_polling(
    repository,
    endpoint,
    masker,
    eligibility_request,
    scenario_override,
    expected_scenario,
):
    endpoint = endpoint.model_copy(update={"scenario_id": "environment-default"})
    initial_body = json.dumps(
        {
            "id": "coverage-pending",
            "statusCode": "R1",
            "plansArray": [{"status": "Active Coverage", "statusCode": "1"}],
        }
    )
    pending_body = json.dumps(
        {"id": "coverage-pending", "statusCode": "0"}
    )
    complete_body = json.dumps(
        {
            "id": "coverage-pending",
            "statusCode": "4",
            "payer": {"name": "Test Health Plan"},
            "plansArray": [{"status": "Active Coverage", "statusCode": "1"}],
        }
    )
    client = FakeAvailityClient(
        response=ApiResponse(status_code=202, body=initial_body),
        get_responses=[
            ApiResponse(status_code=202, body=pending_body),
            ApiResponse(status_code=200, body=complete_body),
        ],
    )
    output = StringIO()
    sink_id = logger.add(output, format="{message}")

    try:
        result = _service(client, repository, endpoint, masker).execute(
            eligibility_request,
            scenario_id=scenario_override,
        )
    finally:
        logger.remove(sink_id)

    expected_header = {MOCK_SCENARIO_HEADER: expected_scenario}
    assert result.success
    assert client.post_headers == [expected_header]
    assert client.get_headers == [expected_header, expected_header]
    assert "POST -> 202" in output.getvalue()
    assert "GET attempt 1 -> 202" in output.getvalue()
    assert "GET attempt 2 -> 200" in output.getvalue()
