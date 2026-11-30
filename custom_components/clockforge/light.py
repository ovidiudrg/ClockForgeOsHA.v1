"""The clock's LEDs as a light: on/off, colour, brightness and effect."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import effect_id, effect_label, effect_list, light_settings


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(ClockForgeLeds(coordinator, uid) for uid in coordinator.data)


class ClockForgeLeds(ClockForgeEntity, LightEntity):
    _attr_translation_key = "leds"
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "leds")
        self._attr_effect_list = effect_list(self.device.get("profile"))

    @property
    def is_on(self) -> bool | None:
        return self.section("lighting").get("enabled")

    @property
    def brightness(self) -> int | None:
        return self.section("lighting").get("brightness")

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        lighting = self.section("lighting")
        rgb = (lighting.get("red"), lighting.get("green"), lighting.get("blue"))
        return rgb if all(isinstance(c, (int, float)) for c in rgb) else None  # type: ignore[return-value]

    @property
    def effect(self) -> str | None:
        return effect_label(self.section("lighting").get("mode"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        mode = None
        if ATTR_EFFECT in kwargs:
            mode = effect_id(kwargs[ATTR_EFFECT], self.device.get("profile"))
            if mode is None:
                raise HomeAssistantError(f"This clock has no effect called {kwargs[ATTR_EFFECT]}")
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        rgb = kwargs.get(ATTR_RGB_COLOR)
        payload = light_settings(on=True, brightness=brightness, rgb=rgb, mode=mode)
        optimistic: dict[tuple[str, str], Any] = {("lighting", "enabled"): True}
        if brightness is not None:
            optimistic[("lighting", "brightness")] = payload["lighting_brightness"]
        if rgb is not None:
            for key in ("red", "green", "blue"):
                optimistic[("lighting", key)] = payload[f"lighting_{key}"]
        if mode is not None:
            optimistic[("lighting", "mode")] = mode
        await self.coordinator.async_command(self.uid, "applySettings", payload, optimistic)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_command(
            self.uid, "applySettings", light_settings(on=False), {("lighting", "enabled"): False}
        )
