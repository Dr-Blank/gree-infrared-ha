"""Button platform for Gree IR integration: send a test command."""

from typing import override

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GreeIrConfigEntry
from .const import CONF_INFRARED_EMITTER_ENTITY_ID
from .entity import GreeIrEmitterEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GreeIrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the test button."""
    async_add_entities([GreeSendTestButton(entry)])


class GreeSendTestButton(GreeIrEmitterEntity, ButtonEntity):
    """Sends the code of the recipe, or the current state when it has none."""

    _attr_translation_key = "send_test"

    def __init__(self, entry: GreeIrConfigEntry) -> None:
        """Initialize the button."""
        super().__init__(entry, unique_id_suffix="send_test")
        self._infrared_emitter_entity_id = entry.data[CONF_INFRARED_EMITTER_ENTITY_ID]

    @override
    async def async_press(self) -> None:
        """Send the test command."""
        async with self._runtime_data.send_lock:
            recipe = self._runtime_data.recipe
            if recipe.code is not None:
                await self._send_command(recipe.build(recipe.code))
            else:
                await self._send_command(self._runtime_data.ac_state.to_command())
