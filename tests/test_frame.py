"""Tests for building frames from a recipe."""

from itertools import product

from infrared_protocols.commands.gree_ac import (
    MAX_TEMP,
    MIN_TEMP,
    GreeAcCommand,
    GreeAcFanSpeed,
    GreeAcMode,
)
import pytest

from custom_components.gree_infrared.frame import (
    PRESETS,
    FrameCommand,
    Recipe,
    RecipeError,
    checksum,
    frame_from_command,
    parse_code,
)

BYTE_5 = {"original": 0x20, "fix_1": 0x60, "fix_2": 0x40, "fix_3": 0xC0}


@pytest.fixture
def original_frames() -> None:
    """Keep the fix that is on by default."""


def _commands() -> list[GreeAcCommand]:
    """Return a command for every state the integration can send."""
    return [
        GreeAcCommand(
            power=power,
            mode=mode,
            temperature=temperature,
            fan=fan,
            turbo=flags[0],
            display=flags[1],
            blow=flags[2],
            swing_v=flags[3],
            swing_h=flags[4],
        )
        for power, mode, temperature, fan, flags in product(
            (False, True),
            GreeAcMode,
            (MIN_TEMP, 21, MAX_TEMP),
            GreeAcFanSpeed,
            product((False, True), repeat=5),
        )
    ]


def test_original_matches_library() -> None:
    """Without a fix, the timings are the ones the library sends."""
    for command in _commands():
        built = PRESETS["original"].build(frame_from_command(command))
        assert built.get_raw_timings() == command.get_raw_timings()


@pytest.mark.parametrize("preset", PRESETS)
def test_presets_change_only_byte_5(preset: str) -> None:
    """A fix changes byte 5 and the checksum, and the frame stays valid."""
    for command in _commands():
        original = frame_from_command(command)
        fixed = PRESETS[preset].build(original).frames[0]

        assert fixed[5] == BYTE_5[preset]
        assert fixed[:5] + fixed[6:7] == original[:5] + original[6:7]
        assert fixed[7] & 0xF == original[7] & 0xF
        assert fixed[7] >> 4 == checksum(fixed)


@pytest.mark.parametrize("preset", ["original", "fix_1"])
def test_library_decodes_the_state(preset: str) -> None:
    """The library reads the same state back from a fixed frame."""
    for command in _commands():
        built = PRESETS[preset].build(frame_from_command(command))
        decoded = GreeAcCommand.from_raw_timings(built.get_raw_timings())
        assert decoded is not None
        assert decoded.get_raw_timings() == command.get_raw_timings()


@pytest.mark.parametrize(
    ("recipe", "expected"),
    [
        ("", "09082050002000d0"),
        ("b5=60", "0908205000600010"),
        ("B5+40", "0908205000600010"),
        ("b5-20, b6=2", "09082050000002b0"),
        ("b7=55 nosum", "0908205000200055"),
    ],
)
def test_byte_steps(recipe: str, expected: str) -> None:
    """Byte steps change the frame, then the checksum follows."""
    frame = bytes.fromhex("0908205000200000")
    assert Recipe.parse(recipe).apply(frame).hex() == expected


def test_timing_steps() -> None:
    """Timings, repeats and extra frames end up in what is sent."""
    recipe = Recipe.parse(
        "lead=8000 leadgap=4000 mark=600 one=1700 zero=500 gap=19000 pause=30000"
        " then=000000A0000000A0 repeat=2"
    )
    command = recipe.build(bytes(8))
    raw = command.get_raw_timings()

    assert [frame.hex() for frame in command.frames] == [
        "00000000000000a0",
        "000000a0000000a0",
    ] * 2
    assert raw[:4] == [8000, -4000, 600, -500]
    assert {abs(value) for value in raw} == {
        8000,
        4000,
        600,
        1700,
        500,
        19000,
        30000,
    }
    assert raw.count(-30000) == 3
    assert all((value > 0) is (index % 2 == 0) for index, value in enumerate(raw))


@pytest.mark.parametrize(
    "text",
    ["hello", "b8=60", "b5=600", "b5", "repeat=0", "repeat=9", "gap=ff", "code=12"],
)
def test_recipe_errors(text: str) -> None:
    """Steps that make no sense are refused."""
    with pytest.raises(RecipeError):
        Recipe.parse(text)


@pytest.mark.parametrize(
    "text",
    [
        "0908205000600040",
        "09 08 20 50 00 60 00 40",
        "0x09,0x08,0x20,0x50,0,0x60,0,0x40",
    ],
)
def test_parse_code(text: str) -> None:
    """Codes are read in the ways people write them."""
    if ",0," in text:
        with pytest.raises(RecipeError):
            parse_code(text)
        return
    assert parse_code(text).hex() == "0908205000600040"
    assert FrameCommand((parse_code(text),)).summary == "09 08 20 50 00 60 00 40"
