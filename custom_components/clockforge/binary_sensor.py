"""Online, motion and occupancy."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    for uid, device in coordinator.data.items():
        entities.append(ClockForgeOnline(coordinator, uid))
        if (device.get("sensors") or {}).get("motion") is not None:
            entities.append(ClockForgeSensorFlag(coordinator, uid, "motion", BinarySensorDeviceClass.MOTION))
            entities.append(ClockForgeSensorFlag(coordinator, uid, "occupancy", BinarySensorDeviceClass.OCCUPANCY))
    async_add_entities(entities)


class ClockForgeOnline(ClockForgeEntity, BinarySensorEntity):
    _attr_translation_key = "online"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    requires_online = False

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "online")

    @property
    def is_on(self) -> bool:
        return bool(self.device.get("online"))


class ClockForgeSensorFlag(ClockForgeEntity, BinarySensorEntity):
    """Motion / occupancy from the radar, as of the clock's last report (up to a minute old)."""

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str, key: str, device_class: BinarySensorDeviceClass) -> None:
        super().__init__(coordinator, uid, key)
        self._key = key
        self._attr_translation_key = key
        self._attr_device_class = device_class

    @property
    def is_on(self) -> bool | None:
        return self.section("sensors").get(self._key)
