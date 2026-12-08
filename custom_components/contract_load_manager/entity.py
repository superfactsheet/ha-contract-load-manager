"""Base entity for Contract Load Manager."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, VERSION
from .coordinator import ContractLoadCoordinator


class ContractLoadManagerEntity(CoordinatorEntity[ContractLoadCoordinator]):
    """Common base for all entities of one config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ContractLoadCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.entry.entry_id)},
            name=self.coordinator.entry.title,
            manufacturer="superfactsheet",
            model="Contract Load Manager",
            sw_version=VERSION,
        )
