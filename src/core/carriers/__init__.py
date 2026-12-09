"""Registry of all available carrier modules. Add new ones to CARRIERS."""

from pathlib import Path

from src.core.carriers.audio_lsb import AudioLsbCarrier
from src.core.carriers.base import Carrier
from src.core.carriers.image_lsb import ImageLsbCarrier
from src.core.carriers.text_zero_width import TextZeroWidthCarrier
from src.core.errors import UnsupportedFileError

CARRIERS: list[Carrier] = [ImageLsbCarrier(), AudioLsbCarrier(), TextZeroWidthCarrier()]


def carrier_for_file(path: Path) -> Carrier:
    suffix = path.suffix.lower()
    for carrier in CARRIERS:
        if suffix in carrier.suffixes:
            return carrier
    raise UnsupportedFileError(suffix or path.name)


__all__ = ["CARRIERS", "Carrier", "carrier_for_file"]
