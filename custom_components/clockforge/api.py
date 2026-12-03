"""Client for the ClockForge relay's integration API (no Home Assistant imports)."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

REQUEST_TIMEOUT_SECONDS = 15


class RelayError(Exception):
    """The relay could not be reached or answered with an error."""

    def __init__(self, code: str, status: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


class RelayAuthError(RelayError):
    """The token is missing, wrong or revoked."""


class RelayRefusedError(RelayError):
    """The relay refused the command (not allowed, unknown clock, bad value)."""


class RelayClient:
    def __init__(self, session: aiohttp.ClientSession, base_url: str, token: str) -> None:
        self._session = session
        self._base = base_url.rstrip("/")
        self._token = token

    async def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        try:
            async with self._session.request(
                method,
                f"{self._base}{path}",
                json=body,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS),
            ) as response:
                payload = await response.json(content_type=None)
                status = response.status
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise RelayError("relay_unreachable") from err

        if not isinstance(payload, dict):
            payload = {}
        code = str(payload.get("error") or f"http_{status}")
        if status in (401, 403) and code in ("integration_token_required", "invalid_integration_token"):
            raise RelayAuthError(code, status)
        if status == 429:
            raise RelayError("rate_limited", status)
        if 400 <= status < 500:
            raise RelayRefusedError(code, status)
        if status >= 500:
            raise RelayError(code, status)
        return payload

    async def devices(self) -> list[dict[str, Any]]:
        payload = await self._request("GET", "/v1/integration/devices")
        devices = payload.get("devices")
        if not isinstance(devices, list):
            raise RelayError("bad_response")
        return [d for d in devices if isinstance(d, dict) and isinstance(d.get("uid"), str)]

    async def command(self, uid: str, command_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        result = await self._request(
            "POST",
            f"/v1/integration/devices/{uid}/commands",
            {"commandType": command_type, "payload": payload or {}},
        )
        command = result.get("command")
        return command if isinstance(command, dict) else {}

    async def install_firmware(self, uid: str) -> dict[str, Any]:
        """Queues the latest stable release the relay offers this clock."""
        return await self._request("POST", f"/v1/integration/devices/{uid}/firmware/install", {})

