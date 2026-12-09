"""Common interface every carrier module implements."""

from pathlib import Path
from typing import Protocol

from src.core import framing


class Carrier(Protocol):
    key: str
    label: str  # German, shown in the GUI
    cover_filter: str  # Qt file dialog filter for cover files
    output_suffix: str
    suffixes: tuple[str, ...]  # file suffixes this carrier can read hidden messages from

    def capacity(self, cover: Path) -> int:
        """Maximum number of framed bytes that fit into `cover`."""
        ...

    def embed(self, cover: Path, data: bytes, output: Path) -> None: ...

    def extract(self, stego: Path) -> framing.Frame: ...
