"""Sensor platform for Gree IR integration: the last code sent."""

from typing import override

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import MAX_LENGTH_STATE_STATE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GreeIrConfigEntry
from .entity import GreeIrTestEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GreeIrConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the last sent code sensor."""
    async_add_entities([GreeLastSentSensor(entry, unique_id_suffix="last_sent")])


class GreeLastSentSensor(GreeIrTestEntity, SensorEntity):
    """Shows the last code sent, for copying into a report."""

    _attr_translation_key = "last_sent"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    @override
    def native_value(self) -> str | None:
        """Return the last code sent."""
        if not self._runtime_data.sent:
            return None
        return self._runtime_data.sent[-1]["sent"][:MAX_LENGTH_STATE_STATE]
