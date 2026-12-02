"""Tubes on/off and wake on motion."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import alarm_day_times, alarm_days, alarm_overrides, alarm_payload, alarm_time


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    entities: list[SwitchEntity] = []
    for uid, device in coordinator.data.items():
        entities.append(ClockForgeTubes(coordinator, uid))
        if (device.get("sensors") or {}).get("motion") is not None:
            entities.append(ClockForgeWakeOnMotion(coordinator, uid))
        if (device.get("sound") or {}).get("available"):
            entities.append(ClockForgeParty(coordinator, uid))
        if (device.get("alarm") or {}).get("enabled") is not None:
            entities.append(ClockForgeAlarm(coordinator, uid))
            entities.append(ClockForgeAlarmSnooze(coordinator, uid))
    async_add_entities(entities)


class ClockForgeTubes(ClockForgeEntity, SwitchEntity):
    _attr_translation_key = "tubes"

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "tubes")

    @property
    def is_on(self) -> bool | None:
        return self.section("display").get("on")

    async def _set(self, on: bool) -> None:
        await self.coordinator.async_command(self.uid, "displayOn", {"enabled": on}, {("display", "on"): on})

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)


class ClockForgeWakeOnMotion(ClockForgeEntity, SwitchEntity):
    _attr_translation_key = "wake_on_motion"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "wake_on_motion")

    @property
    def is_on(self) -> bool | None:
        return self.section("display").get("wakeOnMotion")

    async def _set(self, on: bool) -> None:
        await self.coordinator.async_command(
            self.uid, "applySettings", {"wake_on_motion_enabled": on}, {("display", "wakeOnMotion"): on}
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)


class ClockForgeParty(ClockForgeEntity, SwitchEntity):
    """Party on music (clocks with a microphone): the LEDs follow music with a steady beat."""

    _attr_translation_key = "party"

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "party")

    @property
    def is_on(self) -> bool | None:
        return self.section("sound").get("partyAuto")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        sound = self.section("sound")
        return {"playing": bool(sound.get("party")), "bpm": sound.get("bpm") if sound.get("party") else None}

    async def _set(self, on: bool) -> None:
        await self.coordinator.async_command(
            self.uid, "applySettings", {"extras_party_auto_enabled": on}, {("sound", "partyAuto"): on}
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)


class ClockForgeAlarmEntity(ClockForgeEntity):
    """Shared by the alarm entities: the clock's alarm section and sending a change to it."""

    @property
    def alarm(self) -> dict[str, Any]:
        return self.section("alarm")

    async def _send_alarm(self, payload: dict[str, Any]) -> None:
        await self.coordinator.async_command(self.uid, "applySettings", payload, alarm_overrides(self.alarm, payload))


class ClockForgeAlarm(ClockForgeAlarmEntity, SwitchEntity):
    """The alarm on/off. Its attributes carry the schedule (the dashboard card reads them)."""

    _attr_translation_key = "alarm"

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "alarm")

    @property
    def is_on(self) -> bool | None:
        return self.alarm.get("enabled")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        time = alarm_time(self.alarm)
        return {
            "time": f"{time[0]:02d}:{time[1]:02d}" if time else None,
            "days": alarm_days(self.alarm),
            "times": alarm_day_times(self.alarm),
            "weekly": bool(self.alarm.get("weekly")),
            "snooze": bool(self.alarm.get("snooze")),
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._send_alarm(alarm_payload(self.alarm, enabled=True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send_alarm(alarm_payload(self.alarm, enabled=False))


class ClockForgeAlarmSnooze(ClockForgeAlarmEntity, SwitchEntity):
    _attr_translation_key = "alarm_snooze"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "alarm_snooze")

    @property
    def is_on(self) -> bool | None:
        return self.alarm.get("snooze")

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._send_alarm(alarm_payload(self.alarm, snooze=True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send_alarm(alarm_payload(self.alarm, snooze=False))

