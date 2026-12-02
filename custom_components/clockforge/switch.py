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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    entities: list[SwitchEntity] = []
    for uid, device in coordinator.data.items():
        entities.append(ClockForgeTubes(coordinator, uid))
        if (device.get("sensors") or {}).get("motion") is not None:
            entities.append(ClockForgeWakeOnMotion(coordinator, uid))
        if (device.get("sound") or {}).get("available"):
            entities.append(ClockForgeParty(coordinator, uid))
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
