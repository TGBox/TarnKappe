"""Store the data in a private ancillary PNG chunk.

PNG files consist of chunks (IHDR, IDAT, IEND, ...). Decoders skip unknown ancillary chunks,
so a custom chunk is invisible in every viewer but shows up in any chunk listing tool.
"""

import io
import struct
import zlib
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from src.core import framing
from src.core.errors import NoMessageFoundError, UnsupportedFileError

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Lowercase 1st letter = ancillary, lowercase 2nd = private, uppercase 3rd = reserved bit
# (must be uppercase), lowercase 4th = safe to copy.
CHUNK_TYPE = b"tkSg"
UNLIMITED = 100 * 1024 * 1024


def iter_chunks(png: bytes) -> list[tuple[bytes, bytes, int]]:
    """Return (type, data, start offset) for every chunk of a PNG file."""
    if not png.startswith(PNG_SIGNATURE):
        raise UnsupportedFileError("keine PNG-Datei")
    chunks = []
    offset = len(PNG_SIGNATURE)
    while offset + 8 <= len(png):
        length, chunk_type = struct.unpack_from(">I4s", png, offset)
        chunks.append((chunk_type, png[offset + 8 : offset + 8 + length], offset))
        offset += 12 + length
    return chunks


def _make_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data)
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _as_png(path: Path) -> bytes:
    content = path.read_bytes()
    if content.startswith(PNG_SIGNATURE):
        return content
    try:
        with Image.open(path) as image:
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            return buffer.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedFileError(path.name) from exc


class PngChunkCarrier:
    key = "png_chunk"
    label = "Bild: eigener PNG-Chunk"
    description = (
        "Speichert die Nachricht in einem zusätzlichen Datenblock der PNG-Struktur. "
        "Pixel bleiben unverändert."
    )
    cover_filter = "Bilder (*.png *.bmp *.jpg *.jpeg)"
    output_suffix = ".png"
    suffixes = (".png",)

    def capacity(self, cover: Path) -> int:
        return UNLIMITED

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        png = _as_png(cover)
        chunks = [c for c in iter_chunks(png) if c[0] != CHUNK_TYPE]
        iend_offset = next(offset for chunk_type, _, offset in chunks if chunk_type == b"IEND")
        kept = b"".join(_make_chunk(t, d) for t, d, o in chunks if o < iend_offset and t != b"IEND")
        output.write_bytes(
            PNG_SIGNATURE + kept + _make_chunk(CHUNK_TYPE, data) + _make_chunk(b"IEND", b"")
        )

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame:
        for chunk_type, data, _ in iter_chunks(stego.read_bytes()):
            if chunk_type == CHUNK_TYPE:
                return framing.unpack(data)
        raise NoMessageFoundError()
