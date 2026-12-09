"""Hide data as invisible zero-width Unicode characters inside a plain text."""

from pathlib import Path

import numpy as np

from src.core import framing
from src.core.bits import bits_to_bytes, bytes_to_bits
from src.core.errors import NoMessageFoundError, UnsupportedFileError

ZERO = "\u200b"  # zero width space
ONE = "\u200c"  # zero width non-joiner
# Zero-width characters add no visible length, so capacity is practically unlimited.
UNLIMITED = 10 * 1024 * 1024


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise UnsupportedFileError(f"{path.name} ist keine UTF-8-Textdatei") from exc


class TextZeroWidthCarrier:
    key = "text_zero_width"
    label = "Text: unsichtbare Unicode-Zeichen"
    description = "Fügt nach dem ersten Wort unsichtbare Zero-Width-Zeichen ein. Sichtbar bleibt der Text gleich."
    cover_filter = "Textdateien (*.txt)"
    output_suffix = ".txt"
    suffixes = (".txt",)

    def capacity(self, cover: Path) -> int:
        return UNLIMITED

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        text = _read_text(cover).replace(ZERO, "").replace(ONE, "")
        hidden = "".join(ONE if bit else ZERO for bit in bytes_to_bits(data))
        # Hide after the first word so the text still starts visibly normal.
        split = text.find(" ")
        position = split if split != -1 else len(text)
        output.write_text(text[:position] + hidden + text[position:], encoding="utf-8")

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame:
        bits = [1 if char == ONE else 0 for char in _read_text(stego) if char in (ZERO, ONE)]
        if len(bits) < framing.HEADER_SIZE * 8:
            raise NoMessageFoundError()
        return framing.unpack(bits_to_bytes(np.array(bits[: len(bits) - len(bits) % 8])))
