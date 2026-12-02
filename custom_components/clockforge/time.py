"""The alarm time (on a weekly schedule: the time on every chosen day)."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import alarm_overrides, alarm_payload, alarm_time


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(
        ClockForgeAlarmTime(coordinator, uid)
        for uid, device in coordinator.data.items()
        if (device.get("alarm") or {}).get("enabled") is not None
    )


class ClockForgeAlarmTime(ClockForgeEntity, TimeEntity):
    _attr_translation_key = "alarm_time"

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "alarm_time")

    @property
    def native_value(self) -> time | None:
        at = alarm_time(self.section("alarm"))
        return time(at[0], at[1]) if at else None

    async def async_set_value(self, value: time) -> None:
        alarm = self.section("alarm")
        payload = alarm_payload(alarm, time=(value.hour, value.minute))
        await self.coordinator.async_command(self.uid, "applySettings", payload, alarm_overrides(alarm, payload))
