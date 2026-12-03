"""The clock's firmware as a Home Assistant update: installed, latest from the relay, install."""

from __future__ import annotations

from typing import Any

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity

# Home Assistant shows at most 255 characters as the summary; the full notes open on request.
SUMMARY_LENGTH = 255


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(
        ClockForgeFirmware(coordinator, uid)
        for uid, device in coordinator.data.items()
        if (device.get("firmwareUpdate") or {}).get("installed")
    )


class ClockForgeFirmware(ClockForgeEntity, UpdateEntity):
    """Only the release the relay offers this clock can be installed (latest stable, compatible,
    allowed by its rollout); the clock downloads and checks it itself, then restarts."""

    _attr_translation_key = "firmware_update"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_entity_category = EntityCategory.CONFIG
    _attr_supported_features = (
        UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS | UpdateEntityFeature.RELEASE_NOTES
    )

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "firmware_update")

    @property
    def _firmware(self) -> dict[str, Any]:
        return self.section("firmwareUpdate")

    @property
    def installed_version(self) -> str | None:
        return self._firmware.get("installed")

    @property
    def latest_version(self) -> str | None:
        return self._firmware.get("latest") or self.installed_version

    @property
    def release_summary(self) -> str | None:
        notes = self._firmware.get("notes")
        return notes[:SUMMARY_LENGTH] if isinstance(notes, str) and notes else None

    async def async_release_notes(self) -> str | None:
        return self._firmware.get("notes")

    @property
    def in_progress(self) -> bool:
        return bool(self._firmware.get("installing"))

    @property
    def update_percentage(self) -> int | None:
        progress = self._firmware.get("progress")
        return int(progress) if self.in_progress and isinstance(progress, (int, float)) else None

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        await self.coordinator.async_install_firmware(self.uid)
