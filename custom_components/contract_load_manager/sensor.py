"""Sensors for Contract Load Manager."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    DOMAIN,
    STATE_DISABLED,
    STATE_OK,
    STATE_OVER_LIMIT,
    STATE_SHEDDING,
)
from .coordinator import ContractLoadCoordinator
from .entity import ContractLoadManagerEntity

STATUS_OPTIONS = [STATE_OK, STATE_OVER_LIMIT, STATE_SHEDDING, STATE_DISABLED]

SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="available_power",
        translation_key="available_power",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
    ),
    SensorEntityDescription(
        key="target_amps",
        translation_key="target_amps",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement="A",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="zendure_power",
        translation_key="zendure_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement="W",
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors from a config entry."""
    coordinator: ContractLoadCoordinator = (
        getattr(entry, "runtime_data", None) or hass.data[DOMAIN][entry.entry_id]
    )
    async_add_entities(
        ContractLoadSensor(coordinator, description) for description in SENSORS
    )


class ContractLoadSensor(ContractLoadManagerEntity, SensorEntity):
    """Representation of a Contract Load Manager sensor."""

    def __init__(
        self,
        coordinator: ContractLoadCoordinator,
        description: SensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{description.key}"

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self.async_write_ha_state()

    @property
    def native_value(self) -> float | str | None:
        """Return the sensor value."""
        key = self.entity_description.key
        if key == "available_power":
            return self.coordinator.available_power
        if key == "status":
            if not self.coordinator.enabled:
                return STATE_DISABLED
            return self.coordinator.status
        if key == "target_amps":
            return self.coordinator.target_amps
        if key == "zendure_power":
            return self.coordinator.zendure_actual_power
        return None

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit of the available power sensor (same as source)."""
        if self.entity_description.key == "available_power":
            return self.coordinator.unit
        return super().native_unit_of_measurement

    @property
    def device_class(self) -> SensorDeviceClass | None:
        """Return the device class of the available power sensor."""
        if self.entity_description.key == "available_power":
            if self.coordinator.unit == "VA":
                return SensorDeviceClass.APPARENT_POWER
            return SensorDeviceClass.POWER
        return super().device_class

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose shedding details as attributes of the status sensor."""
        if self.entity_description.key == "status":
            return self.coordinator.diagnostic_attributes
        return None
