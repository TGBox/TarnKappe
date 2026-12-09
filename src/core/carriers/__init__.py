"""Registry of all available carrier modules. Add new ones to CARRIERS."""

from pathlib import Path

from src.core.carriers.append_eof import AppendEofCarrier
from src.core.carriers.audio_lsb import AudioLsbCarrier
from src.core.carriers.base import Carrier
from src.core.carriers.image_lsb import ImageLsbCarrier
from src.core.carriers.jpeg_dct import JpegDctCarrier
from src.core.carriers.png_chunk import PngChunkCarrier
from src.core.carriers.text_zero_width import TextZeroWidthCarrier
from src.core.errors import UnsupportedFileError

CARRIERS: list[Carrier] = [
    ImageLsbCarrier(),
    JpegDctCarrier(),
    PngChunkCarrier(),
    AudioLsbCarrier(),
    TextZeroWidthCarrier(),
    AppendEofCarrier(),
]


def carriers_for_file(path: Path) -> list[Carrier]:
    """All carriers that may have hidden something in `path`, most specific first."""
    suffix = path.suffix.lower()
    matches = [c for c in CARRIERS if suffix in c.suffixes]
    matches += [c for c in CARRIERS if "*" in c.suffixes]
    if not matches:
        raise UnsupportedFileError(suffix or path.name)
    return matches


__all__ = ["CARRIERS", "Carrier", "carriers_for_file"]
