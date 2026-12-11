from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from availity_tx.api.dependencies import (
    get_claim_status_service,
    get_eligibility_service,
    get_settings,
)
from availity_tx.api.exception_handlers import validation_exception_handler
from availity_tx.api.routers.transactions import router
from availity_tx.core.config import Settings
from availity_tx.enums.transaction_type import TransactionType
from availity_tx.schemas.transaction_response import TransactionResponse


class StubService:
    def __init__(self, result: TransactionResponse) -> None:
        self._result = result
        self.scenario_ids: list[str | None] = []

    def execute(self, _request, scenario_id: str | None = None):
        self.scenario_ids.append(scenario_id)
        return self._result


def _client(
    result: TransactionResponse,
    *,
    allow_scenario_override: bool = True,
    service: StubService | None = None,
) -> TestClient:
    app = FastAPI()
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.include_router(router)
    service = service or StubService(result)
    app.dependency_overrides[get_eligibility_service] = lambda: service
    app.dependency_overrides[get_claim_status_service] = lambda: service
    app.dependency_overrides[get_settings] = lambda: Settings(
        availity_client_id="test-client",
        availity_client_secret="test-secret",
        encryption_key="test-encryption-key",
        allow_scenario_override=allow_scenario_override,
    )
    return TestClient(app)


def _failed() -> TransactionResponse:
    return TransactionResponse(
        record_id=1,
        transaction_type=TransactionType.ELIGIBILITY,
        success=False,
        http_status=None,
        error="Availity request timed out",
    )


def _succeeded(transaction_type: TransactionType) -> TransactionResponse:
    return TransactionResponse(
        record_id=1,
        transaction_type=transaction_type,
        success=True,
        http_status=200,
    )


def test_upstream_failure_maps_to_502(member_payload):
    response = _client(_failed()).post("/eligibility", json={"member": member_payload})

    assert response.status_code == 502
    assert response.json()["error"] == "Availity request timed out"


def test_validation_error_does_not_echo_phi(member_payload):
    member_payload["birth_date"] = "not-a-date"

    response = _client(_failed()).post("/eligibility", json={"member": member_payload})

    assert response.status_code == 422
    assert "Jane" not in response.text and "MEM123456" not in response.text


def test_invalid_scenario_id_returns_safe_422(member_payload):
    response = _client(_succeeded(TransactionType.ELIGIBILITY)).post(
        "/eligibility?scenario_id=invalid%20scenario",
        json={"member": member_payload},
    )

    assert response.status_code == 422
    assert "scenario_id" in response.text
    assert "invalid scenario" not in response.text
    assert "Jane" not in response.text
    assert "MEM123456" not in response.text


def test_scenario_override_is_forbidden_when_disabled(member_payload):
    response = _client(
        _succeeded(TransactionType.ELIGIBILITY),
        allow_scenario_override=False,
    ).post(
        "/eligibility?scenario_id=Coverages-Complete-i",
        json={"member": member_payload},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Scenario overrides are disabled"


def test_scenario_id_is_forwarded_for_both_transaction_routes(member_payload):
    cases = (
        ("/eligibility", TransactionType.ELIGIBILITY, {}),
        (
            "/claim-status",
            TransactionType.CLAIM_STATUS,
            {
                "claim_amount": "100.00",
                "service_start_date": "2024-01-01",
                "service_end_date": "2024-01-02",
            },
        ),
    )
    for path, transaction_type, extra in cases:
        service = StubService(_succeeded(transaction_type))
        response = _client(
            _succeeded(transaction_type),
            service=service,
        ).post(
            f"{path}?scenario_id=demo-scenario",
            json={"member": member_payload, **extra},
        )
        assert response.status_code == 200
        assert service.scenario_ids == ["demo-scenario"]
