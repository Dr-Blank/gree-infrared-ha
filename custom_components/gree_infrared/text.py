"""Text platform for Gree IR integration: a recipe to paste."""

from typing import override

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import GreeIrConfigEntry
from .const import DOMAIN
from .entity import GreeIrTestEntity
from .frame import PRESET_CUSTOM, Recipe, RecipeError

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GreeIrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the recipe text."""
    async_add_entities([GreeRecipeText(entry, unique_id_suffix="recipe")])


class GreeRecipeText(GreeIrTestEntity, TextEntity, RestoreEntity):
    """Holds the custom recipe; entering one also selects it."""

    _attr_translation_key = "recipe"

    @property
    @override
    def native_value(self) -> str:
        """Return the custom recipe."""
        return self._runtime_data.custom_recipe

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the custom recipe."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is None:
            return
        try:
            Recipe.parse(last_state.state)
        except RecipeError:
            # Includes the unknown and unavailable states.
            return
        self._runtime_data.custom_recipe = last_state.state

    @override
    async def async_set_value(self, value: str) -> None:
        """Check the recipe, then use it for every frame from now on."""
        value = value.strip().strip("`").strip()
        try:
            Recipe.parse(value)
        except RecipeError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_recipe",
                translation_placeholders={"error": str(err)},
            ) from err
        self._runtime_data.custom_recipe = value
        self._runtime_data.preset = PRESET_CUSTOM
        self._runtime_data.async_update_listeners()
