import time
from collections.abc import Callable
from threading import Lock

import httpx
from pydantic import ValidationError

from availity_tx.core.exceptions import AvailityError
from availity_tx.schemas.token_response import TokenResponse
from availity_tx.utils.safe_post import post_or_raise


class TokenProvider:
    """OAuth2 client-credentials token, cached until shortly before it expires."""

    _LEEWAY_SECONDS = 30

    def __init__(
        self,
        http: httpx.Client,
        token_path: str,
        client_id: str,
        client_secret: str,
        scope: str,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http = http
        self._token_path = token_path
        self._form = {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": scope,
        }
        self._clock = clock
        self._lock = Lock()
        self._token: str | None = None
        self._expires_at = 0.0

    def get_token(self) -> str:
        with self._lock:
            if self._token is None or self._clock() >= self._expires_at:
                self._refresh()
            return self._token

    def _refresh(self) -> None:
        response = post_or_raise(self._http, self._token_path, "Token request", data=self._form)
        try:
            token = TokenResponse.model_validate_json(response.text)
        except ValidationError:
            raise AvailityError("Token response is malformed") from None
        self._token = token.access_token
        self._expires_at = self._clock() + token.expires_in - self._LEEWAY_SECONDS
