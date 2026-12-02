"""The LED effect as a list of its own, so it can be picked on the device page and in dashboards."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import effect_id, effect_label, effect_list, light_settings


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(ClockForgeLedEffect(coordinator, uid) for uid in coordinator.data)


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
