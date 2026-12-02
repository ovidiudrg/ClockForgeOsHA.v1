"""The LED effect as a list of its own, so it can be picked on the device page and in dashboards."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import (
    LED_MODES,
    alarm_tunes,
    effect_id,
    effect_label,
    effect_list,
    led_mode,
    led_mode_payload,
    light_settings,
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(ClockForgeLedEffect(coordinator, uid) for uid in coordinator.data)
    async_add_entities(
        ClockForgeLedMode(coordinator, uid)
        for uid, device in coordinator.data.items()
        if (device.get("lighting") or {}).get("nightOff") is not None
    )
    async_add_entities(
        ClockForgeAlarmTune(coordinator, uid)
        for uid, device in coordinator.data.items()
        if (device.get("alarm") or {}).get("tuneSupported") and alarm_tunes(device.get("profile"))
    )


class ClockForgeLedEffect(ClockForgeEntity, SelectEntity):
    _attr_translation_key = "led_effect"

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "led_effect")
        self._attr_options = effect_list(self.device.get("profile"))

    @property
    def current_option(self) -> str | None:
        return effect_label(self.section("lighting").get("mode"))

    async def async_select_option(self, option: str) -> None:
        mode = effect_id(option, self.device.get("profile"))
        if mode is None:
            raise HomeAssistantError(f"This clock has no effect called {option}")
        # Picking an effect means wanting to see it: the LEDs come on with it, as with the light's effect.
        await self.coordinator.async_command(
            self.uid,
            "applySettings",
            light_settings(on=True, mode=mode),
            {("lighting", "enabled"): True, ("lighting", "mode"): mode},
        )


class ClockForgeAlarmTune(ClockForgeEntity, SelectEntity):
    """The melody the alarm plays, on clocks that have melodies."""

    _attr_translation_key = "alarm_tune"

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "alarm_tune")
        self._tunes = dict(alarm_tunes(self.device.get("profile")))
        self._attr_options = list(self._tunes.values())

    @property
    def current_option(self) -> str | None:
        return self._tunes.get(self.section("alarm").get("tune"))

    async def async_select_option(self, option: str) -> None:
        tune = next((number for number, name in self._tunes.items() if name == option), None)
        if tune is None:
            raise HomeAssistantError(f"This clock has no tune called {option}")
        await self.coordinator.async_command(self.uid, "applySettings", {"alarm_tune": tune}, {("alarm", "tune"): tune})


class ClockForgeLedMode(ClockForgeEntity, SelectEntity):
    """The LEDs on, off, or Auto (off at night by the clock's day/night schedule)."""

    _attr_translation_key = "leds_mode"
    _attr_options = list(LED_MODES)

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "leds_mode")

    @property
    def current_option(self) -> str | None:
        return led_mode(self.section("lighting"))

    async def async_select_option(self, option: str) -> None:
        try:
            payload = led_mode_payload(option)
        except ValueError as err:
            raise HomeAssistantError(f"Unknown LEDs mode {option}") from err
        optimistic = {("lighting", "enabled"): payload["lighting_enabled"]}
        if "lighting_night_off" in payload:
            optimistic[("lighting", "nightOff")] = payload["lighting_night_off"]
        await self.coordinator.async_command(self.uid, "applySettings", payload, optimistic)

