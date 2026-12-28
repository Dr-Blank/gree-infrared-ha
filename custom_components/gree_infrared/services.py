"""Actions for the Gree IR integration."""

import re

import probatio

from homeassistant.components.infrared import async_send_command
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from . import GreeIrConfigEntry
from .const import CONF_INFRARED_EMITTER_ENTITY_ID, DOMAIN
from .frame import FrameCommand, RawCommand, RecipeError, parse_code

SERVICE_SEND_CODE = "send_code"
ATTR_CODE = "code"
ATTR_RAW = "raw"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"

SEND_CODE_SCHEMA = probatio.Schema(
    {
        probatio.Optional(ATTR_CODE): cv.string,
        probatio.Optional(ATTR_RAW): probatio.Any(cv.string, [probatio.Coerce(int)]),
        probatio.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


def _get_entry(hass: HomeAssistant, entry_id: str | None) -> GreeIrConfigEntry:
    """Return the entry to use, which is the only one unless it is given."""
    entries: list[GreeIrConfigEntry] = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED and entry_id in (None, entry.entry_id)
    ]
    if len(entries) != 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="entry_required"
        )
    return entries[0]


def _parse_raw(raw: str | list[int]) -> RawCommand:
    """Return raw timings with the sign each position calls for."""
    try:
        values = (
            [int(value) for value in re.split(r"[\s,\[\]]+", raw) if value]
            if isinstance(raw, str)
            else raw
        )
    except ValueError as err:
        raise RecipeError("raw timings must be whole numbers") from err
    if not values or 0 in values:
        raise RecipeError("raw timings must be numbers other than 0")
    return RawCommand(
        [-abs(value) if index % 2 else abs(value) for index, value in enumerate(values)]
    )


async def _async_send_code(call: ServiceCall) -> None:
    """Send a code or raw timings exactly as given."""
    code: str | None = call.data.get(ATTR_CODE)
    raw: str | list[int] | None = call.data.get(ATTR_RAW)
    if bool(code) == bool(raw):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="code_or_raw"
        )
    entry = _get_entry(call.hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
    try:
        command = (
            FrameCommand(
                tuple(parse_code(line) for line in code.splitlines() if line.strip())
            )
            if code
            else _parse_raw(raw or [])
        )
    except RecipeError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_recipe",
            translation_placeholders={"error": str(err)},
        ) from err
    async with entry.runtime_data.send_lock:
        await async_send_command(
            call.hass,
            entry.data[CONF_INFRARED_EMITTER_ENTITY_ID],
            command,
            context=call.context,
        )
    entry.runtime_data.async_record_sent(command, preset="action")


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    hass.services.async_register(
        DOMAIN, SERVICE_SEND_CODE, _async_send_code, schema=SEND_CODE_SCHEMA
    )
