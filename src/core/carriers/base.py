"""Common interface every carrier module implements."""

from pathlib import Path
from typing import Protocol

from src.core import framing


class Carrier(Protocol):
    key: str
    label: str  # German, shown in the GUI
    description: str  # German one-liner for the GUI
    cover_filter: str  # Qt file dialog filter for cover files
    output_suffix: str | None  # None = keep the cover's suffix
    suffixes: tuple[str, ...]  # suffixes to try when revealing; "*" = any file

    def capacity(self, cover: Path) -> int:
        """Maximum number of framed bytes that fit into `cover`."""
        ...

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        """Write `cover` with `data` hidden to `output`. `key` (from the password) may
        scatter the data; carriers without positions to scatter ignore it."""
        ...

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame: ...
