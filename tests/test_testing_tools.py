"""Tests for the entities and the action used to try out fixes."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry, mock_restore_cache
from pytest_homeassistant.components.infrared import EMITTER_ENTITY_ID
from pytest_homeassistant.components.infrared.common import MockInfraredEmitterEntity

from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import ServiceValidationError

from custom_components.gree_infrared.const import (
    CONF_INFRARED_EMITTER_ENTITY_ID,
    DOMAIN,
)
from custom_components.gree_infrared.frame import FrameCommand

BUTTON = "button.gree_ac_send_test_command"
CLIMATE = "climate.gree_ac"
RECIPE = "text.gree_ac_custom_recipe"
SELECT = "select.gree_ac_wi_fi_fix"
SENSOR = "sensor.gree_ac_last_sent_code"

pytestmark = pytest.mark.usefixtures("init_integration")


@pytest.fixture
def original_frames() -> None:
    """Keep the fix that is on by default."""


@pytest.fixture
def has_receiver() -> bool:
    """Return whether the config entry has an infrared receiver configured."""
    return False


async def _call(hass: HomeAssistant, action: str, entity_id: str, **data: Any) -> None:
    """Call an entity action."""
    domain, service = action.split(".")
    await hass.services.async_call(
        domain, service, {"entity_id": entity_id, **data}, blocking=True
    )


def _state(hass: HomeAssistant, entity_id: str) -> str:
    """Return the state of an entity."""
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


def _last_code(emitter: MockInfraredEmitterEntity) -> str:
    """Return the last code the emitter was asked to send."""
    command = emitter.send_command_calls[-1]
    assert isinstance(command, FrameCommand)
    return command.summary


async def test_climate_uses_selected_fix(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """Climate and switch commands carry the fix, the first one by default."""
    assert _state(hass, SELECT) == "fix_1"

    await _call(hass, "climate.set_hvac_mode", CLIMATE, hvac_mode="cool")
    assert _last_code(mock_infrared_emitter_entity) == "09 00 20 50 00 60 00 90"
    assert _state(hass, SENSOR) == "09 00 20 50 00 60 00 90"

    await _call(hass, "select.select_option", SELECT, option="fix_2")
    await _call(hass, "switch.turn_on", "switch.gree_ac_turbo")
    assert _last_code(mock_infrared_emitter_entity) == "09 00 30 50 00 40 00 70"

    await _call(hass, "select.select_option", SELECT, option="original")
    await _call(hass, "button.press", BUTTON)
    assert _last_code(mock_infrared_emitter_entity) == "09 00 30 50 00 20 00 50"


async def test_pasted_recipe_applies_at_once(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """Pasting a recipe selects it for every command."""
    await _call(hass, "text.set_value", RECIPE, value=" `b5=e2` ")
    assert _state(hass, SELECT) == "custom"
    assert _state(hass, RECIPE) == "b5=e2"

    await _call(hass, "climate.set_hvac_mode", CLIMATE, hvac_mode="cool")
    assert _last_code(mock_infrared_emitter_entity) == "09 00 20 50 00 E2 00 10"


async def test_recipe_code_is_only_sent_by_the_button(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """A full code goes out with the button and leaves the climate entity alone."""
    await _call(
        hass, "text.set_value", RECIPE, value="code=0908205000C20050 nosum repeat=2"
    )
    await _call(hass, "button.press", BUTTON)
    assert (
        _last_code(mock_infrared_emitter_entity)
        == "09 08 20 50 00 C2 00 50 / 09 08 20 50 00 C2 00 50"
    )

    await _call(hass, "climate.set_hvac_mode", CLIMATE, hvac_mode="cool")
    assert _last_code(mock_infrared_emitter_entity).startswith(
        "09 00 20 50 00 20 00 50"
    )


async def test_bad_recipe_changes_nothing(hass: HomeAssistant) -> None:
    """A recipe with a typo is refused and the fix stays."""
    with pytest.raises(ServiceValidationError, match="Nothing was changed"):
        await _call(hass, "text.set_value", RECIPE, value="b5=6O")
    assert _state(hass, SELECT) == "fix_1"
    assert _state(hass, RECIPE) == ""


async def test_send_code_action(
    hass: HomeAssistant, mock_infrared_emitter_entity: MockInfraredEmitterEntity
) -> None:
    """The action sends codes and raw timings exactly as given."""
    await hass.services.async_call(
        DOMAIN,
        "send_code",
        {"code": "09 08 20 50 00 60 00 FF\n000000A0000000A0\n"},
        blocking=True,
    )
    assert (
        _last_code(mock_infrared_emitter_entity)
        == "09 08 20 50 00 60 00 FF / 00 00 00 A0 00 00 00 A0"
    )

    for raw in (
        "9000, 4500, 620, 540",
        "[9000, -4500, 620, -540]",
        [9000, 4500, 620, 540],
    ):
        await hass.services.async_call(DOMAIN, "send_code", {"raw": raw}, blocking=True)
        command = mock_infrared_emitter_entity.send_command_calls[-1]
        assert command.get_raw_timings() == [9000, -4500, 620, -540]
    assert _state(hass, SENSOR) == "raw, 4 timings"


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"code": "0908205000600040", "raw": "1 2"},
        {"code": "0908"},
        {"raw": "9000 abc"},
        {"raw": "9000 0"},
        {"code": "0908205000600040", "config_entry_id": "missing"},
    ],
)
async def test_send_code_action_errors(
    hass: HomeAssistant,
    mock_infrared_emitter_entity: MockInfraredEmitterEntity,
    data: dict[str, Any],
) -> None:
    """Bad input is refused without sending anything."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "send_code", data, blocking=True)
    assert mock_infrared_emitter_entity.send_command_calls == []


async def test_choice_survives_restart(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The fix and the recipe are restored."""
    await hass.config_entries.async_unload(init_integration.entry_id)
    mock_restore_cache(hass, [State(SELECT, "custom"), State(RECIPE, "b5=e2")])
    await hass.config_entries.async_setup(init_integration.entry_id)
    await hass.async_block_till_done()

    assert _state(hass, SELECT) == "custom"
    assert _state(hass, RECIPE) == "b5=e2"


async def test_second_entry_needs_a_choice(hass: HomeAssistant) -> None:
    """With two entries the action asks which one to use."""
    second = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_INFRARED_EMITTER_ENTITY_ID: EMITTER_ENTITY_ID},
    )
    second.add_to_hass(hass)
    await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()

    code = {"code": "0908205000600040"}
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "send_code", code, blocking=True)
    await hass.services.async_call(
        DOMAIN, "send_code", {**code, "config_entry_id": second.entry_id}, blocking=True
    )
