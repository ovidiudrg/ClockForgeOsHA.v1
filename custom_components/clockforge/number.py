"""Tube brightness and the sleep time after the room empties."""

from __future__ import annotations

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

    @property
    def native_value(self) -> float | None:
        return self.section("display").get("brightness")

    async def async_set_native_value(self, value: float) -> None:
        level = clamp(value, MIN_TUBE_BRIGHTNESS, MAX_TUBE_BRIGHTNESS)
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
