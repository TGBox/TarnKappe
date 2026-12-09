"""Append the data behind the official end of any file.

Image viewers, players and PDF readers stop reading at the format's end marker, so trailing
bytes stay invisible. Trivial to spot for anyone who looks at the file size or a hex editor.
"""

import shutil
from pathlib import Path

from src.core import framing
from src.core.errors import CorruptMessageError, NoMessageFoundError

UNLIMITED = 100 * 1024 * 1024


class AppendEofCarrier:
    key = "append_eof"
    label = "Datei: hinter dem Dateiende anhängen"
    description = (
        "Hängt die Nachricht an das Ende einer beliebigen Datei (JPG, PDF, MP3 …). "
        "Die Datei öffnet sich normal, wird aber etwas größer."
    )
    cover_filter = "Alle Dateien (*)"
    output_suffix = None
    suffixes = ("*",)

    def capacity(self, cover: Path) -> int:
        return UNLIMITED

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        if cover.resolve() != output.resolve():
            shutil.copyfile(cover, output)
        with output.open("ab") as handle:
            handle.write(data)

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame:
        content = stego.read_bytes()
        end = len(content)
        # Search backwards for a frame that ends exactly at the end of the file.
        position = content.rfind(framing.MAGIC)
        while position != -1:
            try:
                length = framing.payload_length(content[position : position + framing.HEADER_SIZE])
                if position + framing.frame_size(length) == end:
                    return framing.unpack(content[position:])
            except (NoMessageFoundError, CorruptMessageError):
                pass
            position = content.rfind(framing.MAGIC, 0, position)
        raise NoMessageFoundError()
