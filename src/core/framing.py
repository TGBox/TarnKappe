"""Binary frame around the payload so the reader knows where it ends and whether it is intact.

Layout (big endian):
    magic   3 bytes  b"TK1"
    flags   1 byte   bit 0 = encrypted
    length  4 bytes  payload length
    payload n bytes
    crc32   4 bytes  over flags + length + payload
"""

import struct
import zlib
from dataclasses import dataclass

from src.core.errors import CorruptMessageError, NoMessageFoundError

MAGIC = b"TK1"
FLAG_ENCRYPTED = 0x01
HEADER_SIZE = len(MAGIC) + 1 + 4
CRC_SIZE = 4
_HEADER = struct.Struct(">BI")


@dataclass(frozen=True)
class Frame:
    payload: bytes
    encrypted: bool


def frame_size(payload_length: int) -> int:
    return HEADER_SIZE + payload_length + CRC_SIZE


def pack(frame: Frame) -> bytes:
    flags = FLAG_ENCRYPTED if frame.encrypted else 0
    body = _HEADER.pack(flags, len(frame.payload)) + frame.payload
    return MAGIC + body + struct.pack(">I", zlib.crc32(body))


def payload_length(header: bytes) -> int:
    """Read the payload length from the first HEADER_SIZE bytes, validating the magic."""
    if len(header) < HEADER_SIZE or header[: len(MAGIC)] != MAGIC:
        raise NoMessageFoundError()
    _, length = _HEADER.unpack_from(header, len(MAGIC))
    return length


def unpack(data: bytes) -> Frame:
    """Parse a frame from the start of `data`; trailing bytes are ignored."""
    length = payload_length(data)
    end = frame_size(length)
    if len(data) < end:
        raise NoMessageFoundError()
    body = data[len(MAGIC) : end - CRC_SIZE]
    (crc,) = struct.unpack_from(">I", data, end - CRC_SIZE)
    if zlib.crc32(body) != crc:
        raise CorruptMessageError()
    flags, _ = _HEADER.unpack_from(body)
    return Frame(payload=body[_HEADER.size :], encrypted=bool(flags & FLAG_ENCRYPTED))
