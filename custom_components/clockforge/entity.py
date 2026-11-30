from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import ClockForgeCoordinator


class ClockForgeEntity(CoordinatorEntity[ClockForgeCoordinator]):
    """One entity of one clock. Unavailable while the clock is offline."""

    _attr_has_entity_name = True
    # Shown while the clock is offline (e.g. the "Online" sensor itself overrides this).
    requires_online = True

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str, key: str) -> None:
        super().__init__(coordinator)
        self.uid = uid
        self._attr_unique_id = f"{uid}_{key}"
        device = self.device
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)},
            name=device.get("name") or uid,
            manufacturer=MANUFACTURER,
            model=(device.get("profile") or "").upper() or None,
            sw_version=device.get("firmware"),
            serial_number=uid,
        )

    @property
    def device(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self.uid, {})

    def section(self, name: str) -> dict[str, Any]:
        value = self.device.get(name)
        return value if isinstance(value, dict) else {}

    @property
    def available(self) -> bool:
        if not super().available or self.uid not in (self.coordinator.data or {}):
            return False
        return not self.requires_online or bool(self.device.get("online"))
