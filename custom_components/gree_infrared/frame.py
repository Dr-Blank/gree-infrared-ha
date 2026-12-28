"""Build Gree frames from a recipe, so a frame can be changed without a release.

A recipe is a line of text made of steps separated by spaces, for example
``b5+40 repeat=2``. Bytes are numbered 0 to 7 and their values are hexadecimal;
timings are in microseconds. The checksum in the high nibble of byte 7 is worked
out after the byte steps, unless the recipe contains ``nosum``.
"""

from dataclasses import dataclass, replace
import re
from typing import Self, override

from infrared_protocols.commands import Command
from infrared_protocols.commands.gree_ac import GreeAcCommand

FRAME_BYTES = 8
MODULATION = 38000
MAX_REPEAT = 5
MAX_TIMING = 100000

_BLOCK_BITS = 32
_CHECKSUM_BASE = 10
# Fixed bits the frame carries between its two blocks.
_DIVIDER = (0, 1, 0)
# Spaces longer than this are ones; the encoder uses 540 and 1600.
_ONE_THRESHOLD = 1000

_BYTE_STEP = re.compile(r"b([0-7])([=+-])([0-9a-f]{1,2})")
_VALUE_STEP = re.compile(r"([a-z]+)=([0-9a-f]+)")
_CODE = re.compile(r"[0-9a-f]{16}")


class RecipeError(ValueError):
    """A recipe or code that cannot be understood."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Timings:
    """Pulse lengths of a frame, in microseconds."""

    lead: int = 9000
    leadgap: int = 4500
    mark: int = 620
    one: int = 1600
    zero: int = 540
    gap: int = 19980
    # Space between two frames of one transmission.
    pause: int = 40000


_TIMING_NAMES = ("lead", "leadgap", "mark", "one", "zero", "gap", "pause")


def checksum(frame: bytes | bytearray) -> int:
    """Return the checksum nibble of a frame."""
    total = _CHECKSUM_BASE
    total += sum(byte & 0xF for byte in frame[:4])
    total += sum(byte >> 4 for byte in frame[4:7])
    return total & 0xF


def format_code(frame: bytes) -> str:
    """Return a frame as text, for people to copy."""
    return frame.hex(" ").upper()


def parse_code(text: str) -> bytes:
    """Read one frame of eight hexadecimal bytes."""
    compact = re.sub(r"0x|[\s,:-]", "", text.lower())
    if not _CODE.fullmatch(compact):
        raise RecipeError(f"'{text}' is not a code of 8 hexadecimal bytes")
    return bytes.fromhex(compact)


def frame_from_command(command: GreeAcCommand) -> bytes:
    """Return the eight bytes a library command sends."""
    timings = command.get_raw_timings()
    block_a = timings[2 : 2 + 2 * _BLOCK_BITS]
    start_b = 2 + 2 * (_BLOCK_BITS + len(_DIVIDER)) + 2
    block_b = timings[start_b : start_b + 2 * _BLOCK_BITS]
    bits = [int(-space > _ONE_THRESHOLD) for space in (block_a + block_b)[1::2]]
    return bytes(
        sum(bit << index for index, bit in enumerate(bits[start : start + 8]))
        for start in range(0, len(bits), 8)
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Recipe:
    """Changes to make to a frame before it is sent."""

    steps: tuple[tuple[int, str, int], ...] = ()
    timings: Timings = Timings()
    repeat: int = 1
    fix_checksum: bool = True
    code: bytes | None = None
    then: tuple[bytes, ...] = ()

    @classmethod
    def parse(cls, text: str) -> Self:
        """Read a recipe, raising RecipeError when a step is unknown."""
        steps: list[tuple[int, str, int]] = []
        then: list[bytes] = []
        recipe = cls()
        for step in text.lower().replace(",", " ").split():
            if match := _BYTE_STEP.fullmatch(step):
                steps.append((int(match[1]), match[2], int(match[3], 16)))
                continue
            if step == "nosum":
                recipe = replace(recipe, fix_checksum=False)
                continue
            if not (match := _VALUE_STEP.fullmatch(step)):
                raise RecipeError(f"'{step}' is not a known step")
            name, value = match[1], match[2]
            if name == "code":
                recipe = replace(recipe, code=parse_code(value))
            elif name == "then":
                then.append(parse_code(value))
            elif name in ("repeat", *_TIMING_NAMES):
                limit = MAX_REPEAT if name == "repeat" else MAX_TIMING
                if not value.isdecimal() or not 1 <= int(value) <= limit:
                    raise RecipeError(f"'{step}' needs a number from 1 to {limit}")
                if name == "repeat":
                    recipe = replace(recipe, repeat=int(value))
                else:
                    recipe = replace(
                        recipe, timings=replace(recipe.timings, **{name: int(value)})
                    )
            else:
                raise RecipeError(f"'{step}' is not a known step")
        return replace(recipe, steps=tuple(steps), then=tuple(then))

    def apply(self, frame: bytes) -> bytes:
        """Return the frame with the byte steps applied, in order."""
        data = bytearray(frame)
        for index, operator, value in self.steps:
            if operator == "=":
                data[index] = value
            elif operator == "+":
                data[index] |= value
            else:
                data[index] &= ~value & 0xFF
        if self.fix_checksum:
            data[7] = data[7] & 0xF | checksum(data) << 4
        return bytes(data)

    def build(self, frame: bytes) -> FrameCommand:
        """Return the command sending the frame changed by this recipe."""
        frames = (self.apply(frame), *self.then) * self.repeat
        return FrameCommand(frames, self.timings)


class RawCommand(Command):
    """A command sending timings as they are given."""

    def __init__(self, timings: list[int], modulation: int = MODULATION) -> None:
        """Initialize the command."""
        super().__init__(modulation=modulation)
        self.timings = timings

    @property
    def summary(self) -> str:
        """Return what is sent, for people to read."""
        return f"raw, {len(self.timings)} timings"

    @override
    def get_raw_timings(self) -> list[int]:
        """Return the timings, spaces being negative."""
        return self.timings


class FrameCommand(RawCommand):
    """A command sending one or more frames of eight bytes."""

    def __init__(
        self, frames: tuple[bytes, ...], timings: Timings | None = None
    ) -> None:
        """Initialize the command."""
        self.frames = frames
        pulses = timings or Timings()
        raw: list[int] = []
        for frame in frames:
            if raw:
                raw[-1] = -pulses.pause
            raw += _encode(frame, pulses)
        super().__init__(raw)

    @property
    @override
    def summary(self) -> str:
        """Return what is sent, for people to read."""
        return " / ".join(format_code(frame) for frame in self.frames)


def _encode(frame: bytes, pulses: Timings) -> list[int]:
    """Return the timings of one frame."""

    def encode_bits(bits: list[int]) -> list[int]:
        return [
            timing
            for bit in bits
            for timing in (pulses.mark, -(pulses.one if bit else pulses.zero))
        ]

    bits = [byte >> index & 1 for byte in frame for index in range(8)]
    return [
        pulses.lead,
        -pulses.leadgap,
        *encode_bits([*bits[:_BLOCK_BITS], *_DIVIDER]),
        pulses.mark,
        -pulses.gap,
        *encode_bits(bits[_BLOCK_BITS:]),
        pulses.mark,
        -pulses.gap,
    ]


PRESETS: dict[str, Recipe] = {
    "fix_1": Recipe.parse("b5+40"),
    "fix_2": Recipe.parse("b5=40"),
    "fix_3": Recipe.parse("b5=c0"),
    "original": Recipe(),
}
PRESET_CUSTOM = "custom"
DEFAULT_PRESET = "fix_1"
