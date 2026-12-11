import httpx

from availity_tx.core.exceptions import AvailityError


def get_or_raise(http: httpx.Client, url: str, what: str, **kwargs) -> httpx.Response:
    """GET and turn every failure into a PHI-free AvailityError."""
    try:
        response = http.get(url, **kwargs)
    except httpx.TimeoutException:
        raise AvailityError(f"{what} timed out") from None
    except httpx.HTTPError:
        raise AvailityError(f"{what} failed: network error") from None
    if response.is_error:
        raise AvailityError(
            f"{what} failed with HTTP {response.status_code}",
            http_status=response.status_code,
            body=response.text,
        )
    return response
