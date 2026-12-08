"""Switches for Contract Load Manager."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .coordinator import ContractLoadCoordinator
from .entity import ContractLoadManagerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the switches from a config entry."""
    coordinator: ContractLoadCoordinator = (
        getattr(entry, "runtime_data", None) or hass.data[DOMAIN][entry.entry_id]
    )
    async_add_entities([EnabledSwitch(coordinator)])


class EnabledSwitch(ContractLoadManagerEntity, SwitchEntity, RestoreEntity):
    """Switch to enable/disable the load manager."""

    _attr_translation_key = "enabled"
    _attr_icon = "mdi:power-plug-battery"

    def __init__(self, coordinator: ContractLoadCoordinator) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_enabled"

    @property
    def is_on(self) -> bool:
        """Return true if the manager is enabled."""
        return self.coordinator.enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the manager."""
        self.coordinator.enabled = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the manager (loads are left untouched)."""
        self.coordinator.enabled = False
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Restore the previous state after a restart."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state == "off":
            self.coordinator.enabled = False
