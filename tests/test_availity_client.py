import httpx

from availity_tx.clients.availity_client import AvailityClient
from availity_tx.schemas.endpoint import Endpoint


class StaticTokenProvider:
    def get_token(self) -> str:
        return "test-token"


def test_claim_status_request_has_documented_headers_and_query_params():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(202, json={"claimStatuses": []}, headers={"X-Api-Mock-Response": "true"})

    http = httpx.Client(
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
    )
    client = AvailityClient(http, StaticTokenProvider())

    response = client.post_form(
        Endpoint(
            path="/claim-statuses",
            scenario_id="claim-status-scenario",
            method_override="GET",
            query_params=True,
        ),
        {"payer.id": "PAYER1", "claimNumber": "CLAIM1"},
    )

    request = requests[0]
    assert request.headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert request.headers["X-HTTP-Method-Override"] == "GET"
    assert request.headers["X-Api-Mock-Scenario-ID"] == "claim-status-scenario"
    assert "X-Api-Mock-Response" not in request.headers
    assert "payer.id=PAYER1" in str(request.url)
    assert response.status_code == 202
    assert response.mock_response is True
    http.close()


def test_get_uses_bearer_token_and_scenario_header_without_form_headers():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"claimStatuses": []})

    http = httpx.Client(
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
    )
    client = AvailityClient(http, StaticTokenProvider())

    response = client.get("/claim-statuses/response-123", scenario_id="claim-status-scenario")

    request = requests[0]
    assert request.method == "GET"
    assert request.headers["Authorization"] == "Bearer test-token"
    assert request.headers["Accept"] == "application/json"
    assert request.headers["X-Api-Mock-Scenario-ID"] == "claim-status-scenario"
    assert "Content-Type" not in request.headers
    assert response.status_code == 200
    http.close()
