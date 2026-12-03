"""Polls the relay for the clocks' state and sends their commands."""

from __future__ import annotations

import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import RelayAuthError, RelayClient, RelayError, RelayRefusedError
from .const import DOMAIN, SCAN_INTERVAL
from .model import Overrides

_LOGGER = logging.getLogger(__name__)

# What the relay says when it refuses, in words a user can act on.
REFUSAL_TEXT = {
    "already_current": "This clock already runs the latest firmware.",
    "no_compatible_release": "The relay has no firmware for this clock (or its rollout is paused).",
    "ota_job_already_active": "This clock already has a firmware update in progress.",
    "image_too_large_for_device": "The new firmware does not fit this clock's partitions.",
    "device_not_found": "This clock is not linked to the token's account any more.",
    "integration_command_not_allowed": "Home Assistant may not send this command.",
    "integration_setting_not_allowed": "Home Assistant may not change this setting.",
    "invalid_showMessage_payload": "The message must be 1-64 plain characters.",
    "invalid_notify_payload": "The notification has a value the clock cannot show.",
    "invalid_playShow_payload": "The show has a value the clock cannot play.",
    "rate_limited": "Too many requests to the relay; try again in a minute.",
}


class ClockForgeCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: RelayClient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.entry = entry
        self.client = client
        self._overrides = Overrides()
        self._reported: dict[str, dict[str, Any]] = {}

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            devices = await self.client.devices()
        except RelayAuthError as err:
            raise ConfigEntryAuthFailed("The ClockForge token was refused (revoked?)") from err
        except RelayError as err:
            raise UpdateFailed(f"ClockForge relay: {err.code}") from err
        self._reported = {d["uid"]: d for d in devices}
        return self._with_overrides()

    def _reports(self) -> dict[str, Any]:
        return {uid: d.get("lastSeenAt") for uid, d in self._reported.items()}

    def _with_overrides(self) -> dict[str, dict[str, Any]]:
        return self._overrides.apply(self._reported, time.time(), self._reports())

    async def async_install_firmware(self, uid: str) -> None:
        """Asks the relay to install the latest firmware on the clock; shows it as installing."""
        try:
            await self.client.install_firmware(uid)
        except RelayAuthError as err:
            self.entry.async_start_reauth(self.hass)
            raise HomeAssistantError("The ClockForge token was refused (revoked?)") from err
        except RelayRefusedError as err:
            raise HomeAssistantError(REFUSAL_TEXT.get(err.code, f"The relay refused it: {err.code}")) from err
        except RelayError as err:
            raise HomeAssistantError(f"Could not reach the ClockForge relay: {err.code}") from err
        report = self._reports().get(uid)
        self._overrides.set(uid, "firmwareUpdate", "installing", True, time.time(), report)
        self.async_set_updated_data(self._with_overrides())

    async def async_command(
        self,
        uid: str,
        command_type: str,
        payload: dict[str, Any] | None = None,
        optimistic: dict[tuple[str, str], Any] | None = None,
    ) -> None:
        """Sends a command; shows `optimistic` {(section, key): value} until the clock reports."""
        try:
            await self.client.command(uid, command_type, payload)
        except RelayAuthError as err:
            self.entry.async_start_reauth(self.hass)
            raise HomeAssistantError("The ClockForge token was refused (revoked?)") from err
        except RelayRefusedError as err:
            raise HomeAssistantError(REFUSAL_TEXT.get(err.code, f"The relay refused it: {err.code}")) from err
        except RelayError as err:
            raise HomeAssistantError(f"Could not reach the ClockForge relay: {err.code}") from err
        if optimistic:
            now = time.time()
            report = self._reports().get(uid)
            for (section, key), value in optimistic.items():
                self._overrides.set(uid, section, key, value, now, report)
            self.async_set_updated_data(self._with_overrides())
