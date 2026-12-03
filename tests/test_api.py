import asyncio

import aiohttp
import pytest

from conftest import api

TOKEN = "cfi_" + "t" * 43


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self._body = body

    async def json(self, content_type=None):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, status=200, body=None, raises=None):
        self.status, self.body, self.raises = status, body, raises
        self.calls = []

    def request(self, method, url, json=None, headers=None, timeout=None):
        self.calls.append({"method": method, "url": url, "json": json, "headers": headers})
        if self.raises:
            raise self.raises
        return FakeResponse(self.status, self.body)


def run(coro):
    return asyncio.run(coro)


def test_devices_sends_the_token_and_returns_the_clocks():
    session = FakeSession(body={"devices": [{"uid": "cf6", "name": "Living"}, {"bad": True}]})
    client = api.RelayClient(session, "https://relay.example/", TOKEN)
    devices = run(client.devices())
    assert devices == [{"uid": "cf6", "name": "Living"}]
    call = session.calls[0]
    assert call["url"] == "https://relay.example/v1/integration/devices"
    assert call["headers"]["Authorization"] == f"Bearer {TOKEN}"


def test_command_posts_type_and_payload():
    session = FakeSession(status=201, body={"command": {"id": "c1", "status": "queued"}})
    client = api.RelayClient(session, "https://relay.example", TOKEN)
    result = run(client.command("cf6-ABC", "setBrightness", {"value": 55}))
    assert result == {"id": "c1", "status": "queued"}
    call = session.calls[0]
    assert call["url"] == "https://relay.example/v1/integration/devices/cf6-ABC/commands"
    assert call["json"] == {"commandType": "setBrightness", "payload": {"value": 55}}


def test_a_refused_token_is_an_auth_error():
    client = api.RelayClient(FakeSession(status=401, body={"error": "invalid_integration_token"}), "https://r", TOKEN)
    with pytest.raises(api.RelayAuthError):
        run(client.devices())


def test_a_refused_command_is_not_an_auth_error():
    session = FakeSession(status=403, body={"error": "integration_command_not_allowed"})
    client = api.RelayClient(session, "https://r", TOKEN)
    with pytest.raises(api.RelayRefusedError) as err:
        run(client.command("cf6", "restart"))
    assert err.value.code == "integration_command_not_allowed"


@pytest.mark.parametrize(
    "session, code",
    [
        (FakeSession(raises=aiohttp.ClientConnectionError()), "relay_unreachable"),
        (FakeSession(raises=asyncio.TimeoutError()), "relay_unreachable"),
        (FakeSession(status=502, body=ValueError("not json")), "relay_unreachable"),
        (FakeSession(status=500, body={"error": "boom"}), "boom"),
        (FakeSession(status=429, body={"error": "rate_limited"}), "rate_limited"),
        (FakeSession(status=200, body={"devices": "nope"}), "bad_response"),
    ],
)
def test_relay_trouble_is_a_relay_error(session, code):
    client = api.RelayClient(session, "https://r", TOKEN)
    with pytest.raises(api.RelayError) as err:
        run(client.devices())
    assert err.value.code == code
    assert not isinstance(err.value, api.RelayAuthError)


def test_install_firmware_posts_to_the_install_route():
    session = FakeSession(201, {"job": {"id": "j1"}})
    client = api.RelayClient(session, "https://relay.example", TOKEN)
    run(client.install_firmware("cf6-ABC"))
    call = session.calls[-1]
    assert call["method"] == "POST" and call["url"].endswith("/v1/integration/devices/cf6-ABC/firmware/install")
    assert call["json"] == {}

