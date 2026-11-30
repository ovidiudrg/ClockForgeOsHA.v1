"""ClockForge: nixie and VFD clocks in Home Assistant, through the ClockForge relay."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import RelayClient
from .const import (
    ATTR_BEEPS,
    ATTR_COLOR,
    ATTR_PULSES,
    ATTR_SECONDS,
    ATTR_TEXT,
    ATTR_TUBES,
    CONF_RELAY_URL,
    CONF_TOKEN,
    DOMAIN,
    PLATFORMS,
    SERVICE_NOTIFY,
    SERVICE_SHOW_MESSAGE,
)
from .coordinator import ClockForgeCoordinator
from .model import (
    MAX_MESSAGE_LENGTH,
    MAX_MESSAGE_SECONDS,
    MAX_NOTIFY_BEEPS,
    MAX_NOTIFY_PULSES,
    message_payload,
    notify_payload,
)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SHOW_MESSAGE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_TEXT): vol.All(cv.string, vol.Length(min=1, max=MAX_MESSAGE_LENGTH)),
        vol.Optional(ATTR_SECONDS, default=10): vol.All(vol.Coerce(int), vol.Range(min=1, max=MAX_MESSAGE_SECONDS)),
    }
)


NOTIFY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_COLOR, default=[255, 255, 255]): vol.All(
            vol.ExactSequence((cv.byte, cv.byte, cv.byte)), vol.Coerce(tuple)
        ),
        vol.Optional(ATTR_PULSES, default=3): vol.All(vol.Coerce(int), vol.Range(min=1, max=MAX_NOTIFY_PULSES)),
        vol.Optional(ATTR_TUBES, default=True): cv.boolean,
        vol.Optional(ATTR_BEEPS, default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=MAX_NOTIFY_BEEPS)),
        vol.Optional(ATTR_TEXT): vol.All(cv.string, vol.Length(max=MAX_MESSAGE_LENGTH)),
        vol.Optional(ATTR_SECONDS, default=8): vol.All(vol.Coerce(int), vol.Range(min=1, max=MAX_MESSAGE_SECONDS)),
    }
)


async def _send_to_devices(hass: HomeAssistant, device_ids: list[str], command: str, payload: dict) -> None:
    registry = dr.async_get(hass)
    for device_id in device_ids:
        device = registry.async_get(device_id)
        uid = next((ident for domain, ident in device.identifiers if domain == DOMAIN), None) if device else None
        coordinator = _coordinator_for(hass, device)
        if uid is None or coordinator is None:
            raise ServiceValidationError(f"{device_id} is not a ClockForge clock")
        await coordinator.async_command(uid, command, payload)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def show_message(call: ServiceCall) -> None:
        try:
            payload = message_payload(call.data[ATTR_TEXT], call.data[ATTR_SECONDS])
        except ValueError as err:
            raise ServiceValidationError("The message needs plain characters (letters, digits, punctuation)") from err
        await _send_to_devices(hass, call.data[ATTR_DEVICE_ID], "showMessage", payload)

    async def notify(call: ServiceCall) -> None:
        payload = notify_payload(
            rgb=call.data[ATTR_COLOR],
            pulses=call.data[ATTR_PULSES],
            tubes=call.data[ATTR_TUBES],
            beeps=call.data[ATTR_BEEPS],
            text=call.data.get(ATTR_TEXT),
            seconds=call.data[ATTR_SECONDS],
        )
        await _send_to_devices(hass, call.data[ATTR_DEVICE_ID], "notify", payload)

    hass.services.async_register(DOMAIN, SERVICE_SHOW_MESSAGE, show_message, schema=SHOW_MESSAGE_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_NOTIFY, notify, schema=NOTIFY_SCHEMA)
    return True


def _coordinator_for(hass: HomeAssistant, device: dr.DeviceEntry | None) -> ClockForgeCoordinator | None:
    if device is None:
        return None
    for entry_id in device.config_entries:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry and entry.domain == DOMAIN and isinstance(getattr(entry, "runtime_data", None), ClockForgeCoordinator):
            return entry.runtime_data
    return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    client = RelayClient(async_get_clientsession(hass), entry.data[CONF_RELAY_URL], entry.data[CONF_TOKEN])
    coordinator = ClockForgeCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
