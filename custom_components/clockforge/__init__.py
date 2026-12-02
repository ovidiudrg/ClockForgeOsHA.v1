"""ClockForge: nixie and VFD clocks in Home Assistant, through the ClockForge relay."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .api import RelayClient
from .const import (
    ATTR_BEEPS,
    ATTR_COLOR,
    ATTR_EFFECT,
    ATTR_PULSES,
    ATTR_SECONDS,
    ATTR_SHOW,
    ATTR_START_AT,
    ATTR_START_IN,
    ATTR_TEXT,
    ATTR_TUBES,
    CONF_RELAY_URL,
    CONF_TOKEN,
    DEFAULT_SHOW_START_IN,
    DOMAIN,
    PLATFORMS,
    SERVICE_NOTIFY,
    SERVICE_PLAY_SHOW,
    SERVICE_SET_ALARM,
    SERVICE_SHOW_MESSAGE,
)
from .coordinator import ClockForgeCoordinator
from .model import (
    MAX_MESSAGE_LENGTH,
    MAX_MESSAGE_SECONDS,
    MAX_NOTIFY_BEEPS,
    MAX_NOTIFY_PULSES,
    MAX_SHOW_SECONDS,
    MIN_SHOW_SECONDS,
    SHOWS,
    WEEKDAYS,
    alarm_overrides,
    alarm_payload,
    effect_id,
    message_payload,
    notify_payload,
    show_payload,
)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SET_ALARM_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("enabled"): cv.boolean,
        vol.Optional("time"): cv.time,
        vol.Optional("days"): vol.All(cv.ensure_list, [vol.In(WEEKDAYS)], vol.Length(min=1)),
        vol.Optional("snooze"): cv.boolean,
    }
)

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


# The clocks refuse a show more than a day ahead (Show.cpp).
MAX_SHOW_START_AHEAD = timedelta(hours=24)

PLAY_SHOW_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_SHOW): vol.In(SHOWS),
        vol.Optional(ATTR_EFFECT): cv.string,
        vol.Optional(ATTR_SECONDS, default=30): vol.All(
            vol.Coerce(int), vol.Range(min=MIN_SHOW_SECONDS, max=MAX_SHOW_SECONDS)
        ),
        vol.Optional(ATTR_TUBES, default=True): cv.boolean,
        vol.Exclusive(ATTR_START_IN, "start"): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
        vol.Exclusive(ATTR_START_AT, "start"): cv.datetime,
    }
)


def _resolve_devices(hass: HomeAssistant, device_ids: list[str]) -> list[tuple[ClockForgeCoordinator, str]]:
    """Every chosen device as (coordinator, clock uid); refuses the call if one is not a clock."""
    registry = dr.async_get(hass)
    resolved = []
    for device_id in device_ids:
        device = registry.async_get(device_id)
        uid = next((ident for domain, ident in device.identifiers if domain == DOMAIN), None) if device else None
        coordinator = _coordinator_for(hass, device)
        if uid is None or coordinator is None:
            raise ServiceValidationError(f"{device_id} is not a ClockForge clock")
        resolved.append((coordinator, uid))
    return resolved


async def _send_to_devices(hass: HomeAssistant, device_ids: list[str], command: str, payload: dict) -> None:
    for coordinator, uid in _resolve_devices(hass, device_ids):
        await coordinator.async_command(uid, command, payload)


def _show_start(data: dict) -> datetime:
    """When the show starts (UTC): `start_at` (HA's time zone if it has none) or now + `start_in`."""
    now = dt_util.utcnow()
    start_at = data.get(ATTR_START_AT)
    if start_at is None:
        return now + timedelta(seconds=data.get(ATTR_START_IN, DEFAULT_SHOW_START_IN))
    if start_at.tzinfo is None:
        start_at = start_at.replace(tzinfo=dt_util.get_default_time_zone())
    start = dt_util.as_utc(start_at)
    if start < now:
        raise ServiceValidationError("The start time has already passed")
    if start - now > MAX_SHOW_START_AHEAD:
        raise ServiceValidationError("The start time must be within the next 24 hours")
    return start


def _show_payloads(clocks: list[tuple[ClockForgeCoordinator, str]], data: dict, at_ms: int) -> list[tuple]:
    """One playShow per clock, all checked before any is sent, so a bad pick starts no clock."""
    show = data[ATTR_SHOW]
    label = data.get(ATTR_EFFECT)
    if show == "lights" and not label:
        raise ServiceValidationError("A light show needs an effect")
    payloads = []
    for coordinator, uid in clocks:
        device = (coordinator.data or {}).get(uid, {})
        effect = None
        if show == "lights":
            effect = effect_id(label, device.get("profile"))
            if effect is None:
                raise ServiceValidationError(f"{device.get('name', uid)} cannot play the effect {label}")
        payload = show_payload(
            show=show, at_epoch_ms=at_ms, effect=effect, seconds=data[ATTR_SECONDS], tubes=data[ATTR_TUBES]
        )
        payloads.append((coordinator, uid, payload))
    return payloads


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

    async def play_show(call: ServiceCall) -> None:
        clocks = _resolve_devices(hass, call.data[ATTR_DEVICE_ID])
        # One start time for every clock; each starts on its own NTP time.
        at_ms = int(_show_start(call.data).timestamp() * 1000)
        for coordinator, uid, payload in _show_payloads(clocks, call.data, at_ms):
            await coordinator.async_command(uid, "playShow", payload)

    async def set_alarm(call: ServiceCall) -> None:
        at = call.data.get("time")
        for coordinator, uid in _resolve_devices(hass, call.data[ATTR_DEVICE_ID]):
            alarm = (coordinator.data or {}).get(uid, {}).get("alarm") or {}
            if alarm.get("enabled") is None:
                raise ServiceValidationError(f"{uid} does not report its alarm (older firmware?)")
            payload = alarm_payload(
                alarm,
                enabled=call.data.get("enabled"),
                time=(at.hour, at.minute) if at else None,
                days=call.data.get("days"),
                snooze=call.data.get("snooze"),
            )
            if payload:
                await coordinator.async_command(uid, "applySettings", payload, alarm_overrides(alarm, payload))

    hass.services.async_register(DOMAIN, SERVICE_PLAY_SHOW, play_show, schema=PLAY_SHOW_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SET_ALARM, set_alarm, schema=SET_ALARM_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SHOW_MESSAGE, show_message, schema=SHOW_MESSAGE_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_NOTIFY, notify, schema=NOTIFY_SCHEMA)
    await _async_register_card(hass)
    return True


CARD_FILE = Path(__file__).parent / "frontend" / "clockforge-card.js"
CARD_URL = "/clockforge/clockforge-card.js"


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serves the dashboard card and loads it in every browser (no separate install)."""
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        return  # no web UI (tests, headless setups): nothing to load the card into
    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig
    from homeassistant.loader import async_get_integration

    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(CARD_FILE), cache_headers=False)])
    # The version in the query makes browsers fetch the new card after an update.
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")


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
