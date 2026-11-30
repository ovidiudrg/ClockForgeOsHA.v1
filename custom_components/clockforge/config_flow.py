"""Set up with the relay address and an access token from the relay console (Integrations)."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import RelayAuthError, RelayClient, RelayError
from .const import CONF_RELAY_URL, CONF_TOKEN, DEFAULT_RELAY_URL, DOMAIN

TOKEN_PREFIX = "cfi_"


def _token_id(token: str) -> str:
    """Stable id for the entry without keeping the token in the registry key."""
    return hashlib.sha256(token.encode()).hexdigest()[:16]


class ClockForgeConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _check(self, relay_url: str, token: str) -> tuple[str | None, int]:
        """('error key' or None, number of clocks)."""
        if not relay_url.startswith("https://"):
            return "https_required", 0
        if not token.startswith(TOKEN_PREFIX):
            return "invalid_token_format", 0
        client = RelayClient(async_get_clientsession(self.hass), relay_url, token)
        try:
            devices = await client.devices()
        except RelayAuthError:
            return "invalid_auth", 0
        except RelayError:
            return "cannot_connect", 0
        return None, len(devices)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            relay_url = user_input[CONF_RELAY_URL].strip().rstrip("/")
            token = user_input[CONF_TOKEN].strip()
            error, count = await self._check(relay_url, token)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(_token_id(token))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"ClockForge ({count} {'clock' if count == 1 else 'clocks'})",
                    data={CONF_RELAY_URL: relay_url, CONF_TOKEN: token},
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_RELAY_URL, default=DEFAULT_RELAY_URL): str,
                vol.Required(CONF_TOKEN): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None:
            return self.async_abort(reason="reauth_failed")
        if user_input is not None:
            token = user_input[CONF_TOKEN].strip()
            error, _ = await self._check(entry.data[CONF_RELAY_URL], token)
            if error:
                errors["base"] = error
            else:
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_TOKEN: token}, unique_id=_token_id(token)
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_TOKEN): str}), errors=errors
        )
