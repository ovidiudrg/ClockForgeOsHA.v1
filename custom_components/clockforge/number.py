"""Tube brightness and the sleep time after the room empties."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import MAX_SLEEP_AFTER_SECONDS, MAX_TUBE_BRIGHTNESS, MIN_TUBE_BRIGHTNESS, clamp


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    entities: list[NumberEntity] = []
    for uid, device in coordinator.data.items():
        entities.append(ClockForgeTubeBrightness(coordinator, uid))
        if (device.get("sensors") or {}).get("motion") is not None:
            entities.append(ClockForgeSleepAfter(coordinator, uid))
    async_add_entities(entities)


class ClockForgeTubeBrightness(ClockForgeEntity, NumberEntity):
    _attr_translation_key = "tube_brightness"
    _attr_native_min_value = MIN_TUBE_BRIGHTNESS
    _attr_native_max_value = MAX_TUBE_BRIGHTNESS
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "tube_brightness")

    # The brightness in use now: with auto night mode the clock's night or day level (as its schedule
    # says now), else its manual one. Older firmware does not report it: then the manual brightness.

    @property
    def _active(self) -> bool:
        return self.section("display").get("activeBrightness") is not None

    @property
    def native_value(self) -> float | None:
        display = self.section("display")
        return display.get("activeBrightness") if self._active else display.get("brightness")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        slot = self.section("display").get("brightnessSlot")
        return {"setting": slot} if slot else {}

    async def async_set_native_value(self, value: float) -> None:
        level = clamp(value, MIN_TUBE_BRIGHTNESS, MAX_TUBE_BRIGHTNESS)
        if self._active:
            await self.coordinator.async_command(
                self.uid, "setTubeBrightness", {"value": level}, {("display", "activeBrightness"): level}
            )
        else:
            await self.coordinator.async_command(self.uid, "setBrightness", {"value": level}, {("display", "brightness"): level})


class ClockForgeSleepAfter(ClockForgeEntity, NumberEntity):
    _attr_translation_key = "sleep_after"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_min_value = 0
    _attr_native_max_value = MAX_SLEEP_AFTER_SECONDS
    _attr_native_step = 30
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "sleep_after")

    @property
    def native_value(self) -> float | None:
        return self.section("display").get("sleepAfterSeconds")

    async def async_set_native_value(self, value: float) -> None:
        seconds = clamp(value, 0, MAX_SLEEP_AFTER_SECONDS)
        await self.coordinator.async_command(
            self.uid, "applySettings", {"radar_timeout_sec": seconds}, {("display", "sleepAfterSeconds"): seconds}
        )
