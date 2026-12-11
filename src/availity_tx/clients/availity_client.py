import httpx

from availity_tx.clients.token_provider import TokenProvider
from availity_tx.core.constants import MOCK_RESPONSE_HEADER, MOCK_SCENARIO_HEADER
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.schemas.endpoint import Endpoint
from availity_tx.utils.safe_get import get_or_raise
from availity_tx.utils.safe_post import post_or_raise


class AvailityClient:
    def __init__(self, http: httpx.Client, tokens: TokenProvider) -> None:
        self._http = http
        self._tokens = tokens

    def post_form(self, endpoint: Endpoint, data: dict[str, str]) -> ApiResponse:
        headers = self._headers()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        if endpoint.method_override:
            headers["X-HTTP-Method-Override"] = endpoint.method_override
        if endpoint.scenario_id:
            headers[MOCK_SCENARIO_HEADER] = endpoint.scenario_id

        if endpoint.query_params:
            response = post_or_raise(
                self._http, endpoint.path, "Availity request", params=data, headers=headers
            )
        else:
            response = post_or_raise(
                self._http, endpoint.path, "Availity request", data=data, headers=headers
            )
        mock_response = response.headers.get(MOCK_RESPONSE_HEADER, "").lower() == "true"
        return ApiResponse(status_code=response.status_code, body=response.text, mock_response=mock_response)

    def get(self, path: str, scenario_id: str | None = None) -> ApiResponse:
        headers = self._headers()
        if scenario_id:
            headers[MOCK_SCENARIO_HEADER] = scenario_id
        response = get_or_raise(self._http, path, "Availity request", headers=headers)
        mock_response = response.headers.get(MOCK_RESPONSE_HEADER, "").lower() == "true"
        return ApiResponse(status_code=response.status_code, body=response.text, mock_response=mock_response)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._tokens.get_token()}",
            "Accept": "application/json",
        }
