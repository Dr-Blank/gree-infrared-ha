"""Common entity for Gree IR integration."""

from typing import override

from infrared_protocols.commands import Command
from infrared_protocols.commands.gree_ac import GreeAcCommand

from homeassistant.components.infrared import InfraredEmitterConsumerEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from . import GreeIrConfigEntry
from .const import DOMAIN
from .frame import RawCommand


class GreeIrEntity(Entity):
    """Gree IR base entity providing common device info."""

    _attr_has_entity_name = True

    def __init__(
        self,
        entry: GreeIrConfigEntry,
        unique_id_suffix: str | None = None,
        device_name: str = "Gree AC",
    ) -> None:
        """Initialize Gree IR entity."""
        self._runtime_data = entry.runtime_data
        self._attr_unique_id = (
            entry.entry_id
            if unique_id_suffix is None
            else f"{entry.entry_id}_{unique_id_suffix}"
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=device_name,
            manufacturer="Gree",
        )


class GreeIrEmitterEntity(GreeIrEntity, InfraredEmitterConsumerEntity):
    """Gree IR entity that sends every frame with the selected recipe."""

    @override
    async def _send_command(self, command: Command) -> None:
        """Send a command, applying the recipe to frames built by the library."""
        if isinstance(command, GreeAcCommand):
            command = self._runtime_data.build_command(command)
        await super()._send_command(command)
        if isinstance(command, RawCommand):
            self._runtime_data.async_record_sent(command)


class GreeIrTestEntity(GreeIrEntity):
    """Gree IR entity that follows the recipe and the commands sent."""

    _attr_should_poll = False

    @override
    async def async_added_to_hass(self) -> None:
        """Follow changes made by the other entities."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._runtime_data.async_add_listener(self.async_write_ha_state)
        )
