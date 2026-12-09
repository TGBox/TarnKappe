"""Helpers to write and read bits into the least significant bit (LSB) of integer arrays."""

import hashlib

import numpy as np

from src.core import framing
from src.core.errors import NoMessageFoundError


def bytes_to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def bits_to_bytes(bits: np.ndarray) -> bytes:
    return np.packbits(bits.astype(np.uint8)).tobytes()


def shuffled_order(size: int, key: bytes | None) -> np.ndarray | None:
    """Password-dependent visiting order of carrier positions, or None for sequential order.

    The same key always yields the same permutation, so sender and receiver agree on it.
    """
    if key is None:
        return None
    seed = int.from_bytes(hashlib.sha256(b"TarnKappe-order" + key).digest(), "big")
    return np.random.default_rng(seed).permutation(size)


def embed_lsb(values: np.ndarray, data: bytes, order: np.ndarray | None = None) -> np.ndarray:
    """Return a copy of the unsigned integer array `values` with `data` in its LSBs.

    Bits go to positions 0, 1, 2, ... or, if `order` is given, to order[0], order[1], ...
    """
    bits = bytes_to_bits(data)
    if bits.size > values.size:
        raise ValueError("not enough carrier values")
    result = values.copy()
    positions = np.arange(bits.size) if order is None else order[: bits.size]
    one = values.dtype.type(1)
    result[positions] = (result[positions] & ~one) | bits.astype(values.dtype)
    return result


def extract_lsb(
    values: np.ndarray, byte_count: int, byte_offset: int = 0, order: np.ndarray | None = None
) -> bytes:
    start, stop = byte_offset * 8, (byte_offset + byte_count) * 8
    positions = np.arange(start, stop) if order is None else order[start:stop]
    return bits_to_bytes(values[positions] & 1)


def extract_framed_lsb(values: np.ndarray, order: np.ndarray | None) -> bytes:
    """Read a complete frame (header first, then the announced length) from LSBs."""
    length = framing.payload_length(extract_lsb(values, framing.HEADER_SIZE, order=order))
    if framing.frame_size(length) * 8 > values.size:
        raise NoMessageFoundError()
    return extract_lsb(values, framing.frame_size(length), order=order)
