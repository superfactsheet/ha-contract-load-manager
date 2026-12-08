"""Binary sensors for Contract Load Manager."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ContractLoadCoordinator
from .entity import ContractLoadManagerEntity

BINARY_SENSORS: tuple[BinarySensorEntityDescription, ...] = (
    BinarySensorEntityDescription(
        key="over_limit",
        translation_key="over_limit",
        device_class=BinarySensorDeviceClass.POWER,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary sensors from a config entry."""
    coordinator: ContractLoadCoordinator = (
        getattr(entry, "runtime_data", None) or hass.data[DOMAIN][entry.entry_id]
    )
    async_add_entities(
        OverLimitBinarySensor(coordinator, description) for description in BINARY_SENSORS
    )


class OverLimitBinarySensor(ContractLoadManagerEntity, BinarySensorEntity):
    """Binary sensor that is on when the effective contract limit is exceeded."""

    def __init__(
        self,
        coordinator: ContractLoadCoordinator,
        description: BinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        """Return true if the effective limit is currently exceeded."""
        if not self.coordinator.enabled or self.coordinator.power is None:
            return None
        return self.coordinator.power >= self.coordinator.effective_limit
