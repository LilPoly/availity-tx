from availity_tx.core.constants import MOCK_SCENARIO_HEADER
from availity_tx.core.exceptions import AvailityError
from availity_tx.schemas.api_response import ApiResponse
from availity_tx.schemas.endpoint import Endpoint


class FakeAvailityClient:
    """Returns a canned response or raises a canned error; never touches the network."""

    def __init__(
        self,
        response: ApiResponse | None = None,
        error: AvailityError | None = None,
        get_response: ApiResponse | None = None,
        get_responses: list[ApiResponse] | None = None,
        get_error: AvailityError | None = None,
    ) -> None:
        self._response = response
        self._error = error
        self._get_response = get_response
        self._get_responses = list(get_responses or [])
        self._last_get_response: ApiResponse | None = None
        self._get_error = get_error
        self.last_endpoint: Endpoint | None = None
        self.last_data: dict[str, str] | None = None
        self.get_paths: list[str] = []
        self.post_headers: list[dict[str, str]] = []
        self.get_headers: list[dict[str, str]] = []

    def post_form(self, endpoint: Endpoint, data: dict[str, str]) -> ApiResponse:
        self.last_endpoint = endpoint
        self.last_data = data
        headers = {}
        if endpoint.scenario_id:
            headers[MOCK_SCENARIO_HEADER] = endpoint.scenario_id
        self.post_headers.append(headers)
        if self._error:
            raise self._error
        return self._response

    def get(self, path: str, scenario_id: str | None = None) -> ApiResponse:
        self.get_paths.append(path)
        headers = {}
        if scenario_id:
            headers[MOCK_SCENARIO_HEADER] = scenario_id
        self.get_headers.append(headers)
        if self._get_error:
            raise self._get_error
        if self._get_responses:
            self._last_get_response = self._get_responses.pop(0)
            return self._last_get_response
        if self._last_get_response is not None:
            return self._last_get_response
        if self._get_response is not None:
            return self._get_response
        raise AssertionError("No GET response configured for this test")
