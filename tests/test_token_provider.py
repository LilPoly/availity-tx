import httpx

from availity_tx.clients.token_provider import TokenProvider


def test_token_is_reused_until_expiry():
    calls: list[httpx.Request] = []
    now = [0.0]

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})

    http = httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(handler))
    provider = TokenProvider(http, "/token", "id", "secret", "hipaa", clock=lambda: now[0])

    provider.get_token()
    provider.get_token()
    assert len(calls) == 1

    now[0] = 400.0
    provider.get_token()
    assert len(calls) == 2
