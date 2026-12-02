"""Room and outdoor readings, plus diagnostics."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import ClockForgeCoordinator
from .entity import ClockForgeEntity
from .model import next_alarm


def _get(section: str, key: str) -> Callable[[dict[str, Any]], Any]:
    return lambda device: (device.get(section) or {}).get(key)


def _timestamp(device: dict[str, Any]) -> datetime | None:
    seen = device.get("lastSeenAt")
    if not isinstance(seen, str):
        return None
    try:
        return datetime.fromisoformat(seen.replace("Z", "+00:00"))
    except ValueError:
        return None


@dataclass(frozen=True, kw_only=True)
class ClockForgeSensorDescription(SensorEntityDescription):
    value: Callable[[dict[str, Any]], Any]
    # Created only when the clock reports a value at setup (a clock without that sensor gets none).
    only_if_present: bool = True
    requires_online: bool = True


SENSORS: tuple[ClockForgeSensorDescription, ...] = (
    ClockForgeSensorDescription(
        key="temperature", translation_key="temperature", value=_get("sensors", "temperature"),
        device_class=SensorDeviceClass.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    ),
    ClockForgeSensorDescription(
        key="humidity", translation_key="humidity", value=_get("sensors", "humidity"),
        device_class=SensorDeviceClass.HUMIDITY, native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=0,
    ),
    ClockForgeSensorDescription(
        key="pressure", translation_key="pressure", value=_get("sensors", "pressure"),
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE, native_unit_of_measurement=UnitOfPressure.HPA,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=0,
    ),
    ClockForgeSensorDescription(
        key="illuminance", translation_key="illuminance", value=_get("sensors", "lux"),
        device_class=SensorDeviceClass.ILLUMINANCE, native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ClockForgeSensorDescription(
        key="outdoor_temperature", translation_key="outdoor_temperature", value=_get("outdoor", "temperature"),
        device_class=SensorDeviceClass.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    ),
    ClockForgeSensorDescription(
        key="outdoor_humidity", translation_key="outdoor_humidity", value=_get("outdoor", "humidity"),
        device_class=SensorDeviceClass.HUMIDITY, native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=0,
    ),
    ClockForgeSensorDescription(
        key="wifi_signal", translation_key="wifi_signal", value=_get("system", "rssiDbm"),
        device_class=SensorDeviceClass.SIGNAL_STRENGTH, native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT, entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ClockForgeSensorDescription(
        key="uptime", translation_key="uptime", value=_get("system", "uptimeSeconds"),
        device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False,
    ),
    ClockForgeSensorDescription(
        key="firmware", translation_key="firmware", value=lambda device: device.get("firmware"),
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ClockForgeSensorDescription(
        key="last_seen", translation_key="last_seen", value=_timestamp,
        device_class=SensorDeviceClass.TIMESTAMP, entity_category=EntityCategory.DIAGNOSTIC,
        only_if_present=False, requires_online=False,
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: ClockForgeCoordinator = entry.runtime_data
    async_add_entities(
        ClockForgeSensor(coordinator, uid, description)
        for uid, device in coordinator.data.items()
        for description in SENSORS
        if not description.only_if_present or description.value(device) is not None
    )
    async_add_entities(
        ClockForgeNextAlarm(coordinator, uid)
        for uid, device in coordinator.data.items()
        if (device.get("alarm") or {}).get("enabled") is not None
    )


class ClockForgeNextAlarm(ClockForgeEntity, SensorEntity):
    """When the alarm rings next (the clock keeps Home Assistant's time zone); empty when it is off."""

    _attr_translation_key = "next_alarm"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "next_alarm")

    @property
    def native_value(self) -> datetime | None:
        return next_alarm(self.section("alarm"), dt_util.now())


class ClockForgeSensor(ClockForgeEntity, SensorEntity):
    entity_description: ClockForgeSensorDescription

    def __init__(self, coordinator: ClockForgeCoordinator, uid: str, description: ClockForgeSensorDescription) -> None:
        self.entity_description = description
        self.requires_online = description.requires_online
        super().__init__(coordinator, uid, description.key)

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.device)
