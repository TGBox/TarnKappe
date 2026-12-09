"""Helpers to write and read bits into the least significant bit (LSB) of integer arrays."""

import numpy as np


def bytes_to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def bits_to_bytes(bits: np.ndarray) -> bytes:
    return np.packbits(bits.astype(np.uint8)).tobytes()


def embed_lsb(values: np.ndarray, data: bytes) -> np.ndarray:
    """Return a copy of the unsigned integer array `values` with `data` in its first LSBs."""
    bits = bytes_to_bits(data)
    if bits.size > values.size:
        raise ValueError("not enough carrier values")
    result = values.copy()
    one = values.dtype.type(1)
    result[: bits.size] = (result[: bits.size] & ~one) | bits.astype(values.dtype)
    return result


def extract_lsb(values: np.ndarray, byte_count: int, byte_offset: int = 0) -> bytes:
    start = byte_offset * 8
    bits = values[start : start + byte_count * 8] & 1
    return bits_to_bytes(bits)
