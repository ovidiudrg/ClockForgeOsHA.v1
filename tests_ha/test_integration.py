"""The integration in a real Home Assistant, with the relay faked by aioclient_mock."""

from __future__ import annotations

import copy
import json

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clockforge.const import CONF_RELAY_URL, CONF_TOKEN, DOMAIN

RELAY = "https://relay.example"
TOKEN = "cfi_" + "a" * 43
DEVICES_URL = f"{RELAY}/v1/integration/devices"

CF6 = {
    "uid": "cf6-4C2E3DB267AC",
    "name": "Living room",
    "profile": "cf6",
    "online": True,
    "lastSeenAt": "2026-11-30T11:59:10.000Z",
    "firmware": "cf6-stable-20261130-r1",
    "display": {"on": True, "tubesOn": True, "brightness": 80, "wakeOnMotion": True, "sleepAfterSeconds": 600},
    "lighting": {"enabled": True, "mode": 15, "speed": 120, "brightness": 128, "red": 255, "green": 110, "blue": 20, "nightOff": False},
    "sensors": {"temperature": 21.5, "humidity": 40, "pressure": None, "lux": None, "motion": False, "occupancy": True},
    "outdoor": {"temperature": 4.5, "humidity": 80, "pressure": 1012},
    "system": {"uptimeSeconds": 3600, "rssiDbm": -58, "freeHeapBytes": 90000, "minFreeHeapBytes": 41000},
    "sound": {"available": True, "partyAuto": True, "party": True, "music": True, "bpm": 124},
    "firmwareUpdate": {
        "installed": "cf6-stable-20261202-r6", "latest": "cf6-stable-20261203-r1",
        "notes": "Party on music in Home Assistant.", "installing": False, "progress": None,
    },
    "alarm": {
        "enabled": True, "hour": 6, "minute": 0, "weekly": True, "daysMask": 62,
        "weeklyHours": [9, 7, 7, 7, 7, 7, 9], "weeklyMinutes": [0, 30, 30, 30, 30, 15, 0],
        "snooze": True, "tune": 0, "tuneSupported": True,
    },
}
CF4 = {
    **copy.deepcopy(CF6),
    "uid": "cf4-30E237BD9E7C",
    "name": "Bedroom",
    "profile": "cf4",
    "online": False,
    "sensors": {"temperature": None, "humidity": None, "pressure": None, "lux": None, "motion": None, "occupancy": None},
    "sound": {"available": False, "partyAuto": None, "party": None, "music": None, "bpm": None},
}


def mock_relay(aioclient_mock, devices=None, status=200):
    aioclient_mock.clear_requests()
    body = {"devices": devices if devices is not None else [copy.deepcopy(CF6), copy.deepcopy(CF4)]}
    aioclient_mock.get(DEVICES_URL, status=status, json=body if status == 200 else {"error": "invalid_integration_token"})
    for uid in (CF6["uid"], CF4["uid"]):
        aioclient_mock.post(
            f"{RELAY}/v1/integration/devices/{uid}/commands",
            status=201,
            json={"command": {"id": "c1", "status": "queued"}},
        )


def commands(aioclient_mock):
    return [json.loads(json.dumps(call[2])) for call in aioclient_mock.mock_calls if call[0] == "POST"]


async def setup_entry(hass: HomeAssistant, aioclient_mock) -> MockConfigEntry:
    mock_relay(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_RELAY_URL: RELAY, CONF_TOKEN: TOKEN}, unique_id="x")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_creates_an_entry(hass: HomeAssistant, aioclient_mock) -> None:
    mock_relay(aioclient_mock)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_RELAY_URL: RELAY + "/", CONF_TOKEN: f" {TOKEN} "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "ClockForge (2 clocks)"
    assert result["data"] == {CONF_RELAY_URL: RELAY, CONF_TOKEN: TOKEN}


@pytest.mark.parametrize(
    ("url", "token", "status", "error"),
    [
        ("http://relay.example", TOKEN, 200, "https_required"),
        (RELAY, "not-a-token", 200, "invalid_token_format"),
        (RELAY, TOKEN, 401, "invalid_auth"),
    ],
)
async def test_config_flow_errors(hass: HomeAssistant, aioclient_mock, url, token, status, error) -> None:
    mock_relay(aioclient_mock, status=status)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_RELAY_URL: url, CONF_TOKEN: token})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_entities_follow_each_clocks_hardware(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)

    light = hass.states.get("light.living_room_leds")
    assert light.state == "on"
    assert light.attributes["effect"] == "Aurora"
    assert light.attributes["rgb_color"] == (255, 110, 20)
    assert "Aurora" in light.attributes["effect_list"]
    assert hass.states.get("switch.living_room_tubes").state == "on"
    assert hass.states.get("number.living_room_tube_brightness").state == "80"
    assert hass.states.get("sensor.living_room_temperature").state == "21.5"
    assert hass.states.get("binary_sensor.living_room_occupancy").state == "on"
    assert hass.states.get("sensor.living_room_pressure") is None, "no pressure sensor on this clock"

    # cf4: no radar, PWM LEDs, offline.
    assert hass.states.get("switch.bedroom_wake_on_motion") is None
    assert hass.states.get("binary_sensor.bedroom_motion") is None
    assert hass.states.get("light.bedroom_leds").state == "unavailable"
    assert hass.states.get("binary_sensor.bedroom_online").state == "off"

    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    assert device.name == "Living room" and device.sw_version == "cf6-stable-20261130-r1"


async def test_light_commands_and_optimistic_state(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    await hass.services.async_call(
        "light", "turn_on", {ATTR_ENTITY_ID: "light.living_room_leds", "effect": "Rainbow", "rgb_color": (0, 0, 255)}, blocking=True
    )
    sent = commands(aioclient_mock)[-1]
    assert sent == {
        "commandType": "applySettings",
        "payload": {"lighting_enabled": True, "lighting_red": 0, "lighting_green": 0, "lighting_blue": 255, "lighting_mode": 2},
    }
    light = hass.states.get("light.living_room_leds")
    assert light.attributes["effect"] == "Rainbow", "shown at once, before the clock reports"

    await hass.services.async_call("light", "turn_off", {ATTR_ENTITY_ID: "light.living_room_leds"}, blocking=True)
    assert commands(aioclient_mock)[-1]["payload"] == {"lighting_enabled": False}
    assert hass.states.get("light.living_room_leds").state == "off"


async def test_led_effect_list(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    effect = hass.states.get("select.living_room_led_effect")
    assert effect.state == "Aurora"
    assert "Rainbow" in effect.attributes["options"] and "Weather mood" in effect.attributes["options"]

    await hass.services.async_call(
        "select", "select_option", {ATTR_ENTITY_ID: "select.living_room_led_effect", "option": "Rainbow"}, blocking=True
    )
    assert commands(aioclient_mock)[-1] == {
        "commandType": "applySettings",
        "payload": {"lighting_enabled": True, "lighting_mode": 2},
    }
    assert hass.states.get("select.living_room_led_effect").state == "Rainbow", "shown at once"
    assert hass.states.get("light.living_room_leds").attributes["effect"] == "Rainbow", "the light follows"


async def test_tubes_brightness_and_buttons(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    await hass.services.async_call("switch", "turn_off", {ATTR_ENTITY_ID: "switch.living_room_tubes"}, blocking=True)
    assert commands(aioclient_mock)[-1] == {"commandType": "displayOn", "payload": {"enabled": False}}
    assert hass.states.get("switch.living_room_tubes").state == "off"

    await hass.services.async_call(
        "number", "set_value", {ATTR_ENTITY_ID: "number.living_room_tube_brightness", "value": 55}, blocking=True
    )
    assert commands(aioclient_mock)[-1] == {"commandType": "setBrightness", "payload": {"value": 55}}

    await hass.services.async_call("button", "press", {ATTR_ENTITY_ID: "button.living_room_cathode_protection"}, blocking=True)
    assert commands(aioclient_mock)[-1] == {"commandType": "cathodeProtect", "payload": {}}


async def test_a_refused_command_is_reported(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        f"{RELAY}/v1/integration/devices/{CF6['uid']}/commands",
        status=403,
        json={"error": "integration_command_not_allowed"},
    )
    with pytest.raises(HomeAssistantError, match="may not send"):
        await hass.services.async_call("button", "press", {ATTR_ENTITY_ID: "button.living_room_sync_time"}, blocking=True)


async def test_a_revoked_token_asks_for_a_new_one(hass: HomeAssistant, aioclient_mock) -> None:
    mock_relay(aioclient_mock, status=401)
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_RELAY_URL: RELAY, CONF_TOKEN: TOKEN}, unique_id="x")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(flow["context"]["source"] == "reauth" for flow in flows)


async def test_notify_service(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    registry = dr.async_get(hass)
    cf6 = registry.async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    cf4 = registry.async_get_device(identifiers={(DOMAIN, CF4["uid"])})
    await hass.services.async_call(
        DOMAIN,
        "notify",
        {"device_id": [cf6.id, cf4.id], "color": [0, 120, 255], "pulses": 5, "beeps": 2, "text": "Door bell"},
        blocking=True,
    )
    sent = commands(aioclient_mock)[-2:]
    expected = {
        "commandType": "notify",
        "payload": {"red": 0, "green": 120, "blue": 255, "pulses": 5, "tubes": True, "beeps": 2, "text": "Door bell", "seconds": 8},
    }
    assert sent == [expected, expected], "one command per clock"

    await hass.services.async_call(DOMAIN, "notify", {"device_id": [cf6.id]}, blocking=True)
    assert commands(aioclient_mock)[-1]["payload"] == {"red": 255, "green": 255, "blue": 255, "pulses": 3, "tubes": True, "beeps": 0}


async def test_notify_refuses_out_of_range(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    import voluptuous as vol

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "notify", {"device_id": [device.id], "pulses": 50}, blocking=True)


async def test_show_message_service(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    await hass.services.async_call(
        DOMAIN, "show_message", {"device_id": [device.id], "text": "Door bell", "seconds": 8}, blocking=True
    )
    assert commands(aioclient_mock)[-1] == {"commandType": "showMessage", "payload": {"text": "Door bell", "seconds": 8}}


async def test_play_show_starts_every_clock_at_the_same_moment(hass: HomeAssistant, aioclient_mock) -> None:
    import time

    await setup_entry(hass, aioclient_mock)
    registry = dr.async_get(hass)
    cf6 = registry.async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    cf4 = registry.async_get_device(identifiers={(DOMAIN, CF4["uid"])})
    before = int(time.time() * 1000)
    await hass.services.async_call(
        DOMAIN,
        "play_show",
        {"device_id": [cf6.id, cf4.id], "show": "lights", "effect": "Rainbow", "seconds": 60, "start_in": 10},
        blocking=True,
    )
    sent = commands(aioclient_mock)[-2:]
    assert [c["commandType"] for c in sent] == ["playShow", "playShow"]
    assert sent[0]["payload"] == sent[1]["payload"], "same effect, same start on both clocks"
    payload = sent[0]["payload"]
    assert payload["effect"] == 2 and payload["seconds"] == 60 and payload["show"] == "lights"
    assert before + 9000 <= payload["at"] <= int(time.time() * 1000) + 11000


async def test_play_show_refuses_an_effect_one_clock_lacks(hass: HomeAssistant, aioclient_mock) -> None:
    from homeassistant.exceptions import ServiceValidationError

    await setup_entry(hass, aioclient_mock)
    registry = dr.async_get(hass)
    cf6 = registry.async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    cf4 = registry.async_get_device(identifiers={(DOMAIN, CF4["uid"])})
    count = len(commands(aioclient_mock))
    with pytest.raises(ServiceValidationError, match="Bedroom"):
        await hass.services.async_call(
            DOMAIN, "play_show", {"device_id": [cf6.id, cf4.id], "show": "lights", "effect": "Aurora"}, blocking=True
        )
    with pytest.raises(ServiceValidationError, match="needs an effect"):
        await hass.services.async_call(DOMAIN, "play_show", {"device_id": [cf6.id], "show": "lights"}, blocking=True)
    with pytest.raises(ServiceValidationError, match="passed"):
        await hass.services.async_call(
            DOMAIN,
            "play_show",
            {"device_id": [cf6.id], "show": "celebration", "start_at": "2020-01-01 10:00:00"},
            blocking=True,
        )
    assert len(commands(aioclient_mock)) == count, "nothing sent to any clock"


async def test_play_show_celebration(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    cf4 = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, CF4["uid"])})
    await hass.services.async_call(DOMAIN, "play_show", {"device_id": [cf4.id], "show": "celebration"}, blocking=True)
    payload = commands(aioclient_mock)[-1]["payload"]
    assert "effect" not in payload and payload["show"] == "celebration" and payload["seconds"] == 30


async def test_dashboard_card_is_served_and_loaded(hass: HomeAssistant) -> None:
    from pathlib import Path
    from unittest.mock import AsyncMock, MagicMock, patch

    from custom_components.clockforge import CARD_FILE, CARD_URL, _async_register_card

    hass.config.components.add("frontend")
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    with patch("homeassistant.components.frontend.add_extra_js_url") as add_js:
        await _async_register_card(hass)
    (static,) = hass.http.async_register_static_paths.call_args.args[0]
    assert static.url_path == CARD_URL and Path(static.path) == CARD_FILE and CARD_FILE.is_file()
    url = add_js.call_args.args[1]
    assert url.startswith(f"{CARD_URL}?v=") and url != f"{CARD_URL}?v=", "versioned, so browsers fetch a new card"


async def test_no_card_without_a_web_ui(hass: HomeAssistant) -> None:
    from unittest.mock import patch

    from custom_components.clockforge import _async_register_card

    with patch("homeassistant.components.frontend.add_extra_js_url") as add_js:
        await _async_register_card(hass)
    add_js.assert_not_called()


async def test_party_on_music_switch(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    party = hass.states.get("switch.living_room_party_on_music")
    assert party.state == "on"
    assert party.attributes["playing"] is True and party.attributes["bpm"] == 124
    assert hass.states.get("switch.bedroom_party_on_music") is None, "no microphone on this clock"

    await hass.services.async_call("switch", "turn_off", {ATTR_ENTITY_ID: "switch.living_room_party_on_music"}, blocking=True)
    assert commands(aioclient_mock)[-1] == {"commandType": "applySettings", "payload": {"extras_party_auto_enabled": False}}
    assert hass.states.get("switch.living_room_party_on_music").state == "off", "shown at once"


async def test_tube_brightness_follows_the_setting_in_use(hass: HomeAssistant, aioclient_mock) -> None:
    cf6 = copy.deepcopy(CF6)
    cf6["display"].update({"activeBrightness": 18, "brightnessSlot": "night"})
    mock_relay(aioclient_mock, devices=[cf6, CF4])
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_RELAY_URL: RELAY, CONF_TOKEN: TOKEN})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    tubes = hass.states.get("number.living_room_tube_brightness")
    assert tubes.state == "18", "the night level in use, not the manual 80"
    assert tubes.attributes["setting"] == "night"
    await hass.services.async_call(
        "number", "set_value", {ATTR_ENTITY_ID: "number.living_room_tube_brightness", "value": 30}, blocking=True
    )
    assert commands(aioclient_mock)[-1] == {"commandType": "setTubeBrightness", "payload": {"value": 30}}
    assert hass.states.get("number.living_room_tube_brightness").state == "30", "shown at once"


async def test_alarm_entities_show_the_schedule(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    alarm = hass.states.get("switch.living_room_alarm")
    assert alarm.state == "on"
    assert alarm.attributes["days"] == ["mon", "tue", "wed", "thu", "fri"]
    assert alarm.attributes["times"]["fri"] == "07:15" and alarm.attributes["time"] == "07:30"
    assert hass.states.get("time.living_room_alarm_time").state == "07:30:00"
    assert hass.states.get("switch.living_room_alarm_snooze").state == "on"
    assert hass.states.get("sensor.living_room_next_alarm").state not in ("unknown", "unavailable")
    assert hass.states.get("select.living_room_alarm_tune") is None, "cf6 only beeps"


async def test_alarm_time_on_a_weekly_schedule_sets_every_chosen_day(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    await hass.services.async_call(
        "time", "set_value", {ATTR_ENTITY_ID: "time.living_room_alarm_time", "time": "06:40:00"}, blocking=True
    )
    payload = commands(aioclient_mock)[-1]["payload"]
    assert payload["alarm_weekly_day1_hour"] == 6 and payload["alarm_weekly_day5_minute"] == 40
    assert "alarm_weekly_day0_hour" not in payload, "Sunday is off"
    assert hass.states.get("switch.living_room_alarm").attributes["times"]["fri"] == "06:40", "shown at once"


async def test_set_alarm_service_days_and_time(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    cf6 = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, CF6["uid"])})
    await hass.services.async_call(
        DOMAIN, "set_alarm", {"device_id": [cf6.id], "time": "08:00", "days": ["sat", "sun"]}, blocking=True
    )
    payload = commands(aioclient_mock)[-1]["payload"]
    assert payload["alarm_weekly_enabled"] is True and payload["alarm_weekly_enabled_mask"] == 65
    assert payload["alarm_weekly_day0_hour"] == 8 and payload["alarm_weekly_day6_hour"] == 8
    alarm = hass.states.get("switch.living_room_alarm")
    assert alarm.attributes["days"] == ["sat", "sun"]

    await hass.services.async_call(DOMAIN, "set_alarm", {"device_id": [cf6.id], "enabled": False}, blocking=True)
    assert commands(aioclient_mock)[-1]["payload"] == {"alarm_enabled": False}
    assert hass.states.get("switch.living_room_alarm").state == "off"
    assert hass.states.get("sensor.living_room_next_alarm").state == "unknown", "no next alarm when off"


async def test_leds_mode_on_auto_off(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    mode = hass.states.get("select.living_room_leds_mode")
    assert mode.state == "on" and mode.attributes["options"] == ["on", "auto", "off"]
    await hass.services.async_call(
        "select", "select_option", {ATTR_ENTITY_ID: "select.living_room_leds_mode", "option": "auto"}, blocking=True
    )
    assert commands(aioclient_mock)[-1] == {
        "commandType": "applySettings",
        "payload": {"lighting_enabled": True, "lighting_night_off": True},
    }
    assert hass.states.get("select.living_room_leds_mode").state == "auto", "shown at once"
    await hass.services.async_call(
        "select", "select_option", {ATTR_ENTITY_ID: "select.living_room_leds_mode", "option": "off"}, blocking=True
    )
    assert commands(aioclient_mock)[-1]["payload"] == {"lighting_enabled": False}
    assert hass.states.get("light.living_room_leds").state == "off"


async def test_firmware_update_entity_installs_the_relays_release(hass: HomeAssistant, aioclient_mock) -> None:
    await setup_entry(hass, aioclient_mock)
    aioclient_mock.post(
        f"{RELAY}/v1/integration/devices/{CF6['uid']}/firmware/install", status=201, json={"job": {"id": "j1", "status": "queued"}}
    )
    update = hass.states.get("update.living_room_firmware")
    assert update.state == "on", "a newer release is offered"
    assert update.attributes["installed_version"] == "cf6-stable-20261202-r6"
    assert update.attributes["latest_version"] == "cf6-stable-20261203-r1"
    assert update.attributes["release_summary"] == "Party on music in Home Assistant."

    await hass.services.async_call("update", "install", {ATTR_ENTITY_ID: "update.living_room_firmware"}, blocking=True)
    posts = [call for call in aioclient_mock.mock_calls if call[0] == "POST" and str(call[1]).endswith("/firmware/install")]
    assert len(posts) == 1, "only the install route, never a version the caller picks"
    assert hass.states.get("update.living_room_firmware").attributes["in_progress"] is True, "shown at once"

