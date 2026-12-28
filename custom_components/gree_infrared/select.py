"""Select platform for Gree IR integration: which fix frames are sent with."""

from typing import override

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import GreeIrConfigEntry
from .entity import GreeIrTestEntity
from .frame import PRESET_CUSTOM, PRESETS

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GreeIrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the fix select."""
    async_add_entities([GreeFixSelect(entry, unique_id_suffix="fix")])


class GreeFixSelect(GreeIrTestEntity, SelectEntity, RestoreEntity):
    """Chooses the fix every frame is sent with."""

    _attr_translation_key = "fix"
    _attr_options = [*PRESETS, PRESET_CUSTOM]

    @property
    @override
    def current_option(self) -> str:
        """Return the selected fix."""
        return self._runtime_data.preset

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the selected fix."""
        await super().async_added_to_hass()
        if (
            last_state := await self.async_get_last_state()
        ) is not None and last_state.state in self.options:
            self._runtime_data.preset = last_state.state

    @override
    async def async_select_option(self, option: str) -> None:
        """Select a fix."""
        self._runtime_data.preset = option
        self._runtime_data.async_update_listeners()
