"""One-shot actions: cathode protection, time sync, stop a ringing alarm."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity

# key, relay command, entity category
BUTTONS: tuple[tuple[str, str, EntityCategory | None], ...] = (
    ("cathode_protection", "cathodeProtect", EntityCategory.CONFIG),
    ("sync_time", "syncTime", EntityCategory.CONFIG),
    ("stop_alarm", "alarmStop", None),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(
        ClockForgeButton(coordinator, uid, key, command, category)
        for uid in coordinator.data
        for key, command, category in BUTTONS
    )


class ClockForgeButton(ClockForgeEntity, ButtonEntity):
    def __init__(
        self, coordinator: ClockForgeCoordinator, uid: str, key: str, command: str, category: EntityCategory | None
    ) -> None:
        super().__init__(coordinator, uid, key)
        self._command = command
        self._attr_translation_key = key
        self._attr_entity_category = category

    async def async_press(self) -> None:
        await self.coordinator.async_command(self.uid, self._command)
