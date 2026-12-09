"""High-level hide/reveal API used by the GUI."""

from pathlib import Path

from src.core import crypto, framing
from src.core.carriers import Carrier, carrier_for_file
from src.core.errors import CapacityError, PasswordRequiredError


def hidden_size(message: str, password: str | None) -> int:
    """Number of bytes the framed (and optionally encrypted) message occupies."""
    size = len(message.encode("utf-8"))
    if password:
        size += crypto.OVERHEAD
    return framing.frame_size(size)


def hide(carrier: Carrier, cover: Path, output: Path, message: str, password: str | None) -> None:
    payload = message.encode("utf-8")
    if password:
        payload = crypto.encrypt(payload, password)
    data = framing.pack(framing.Frame(payload=payload, encrypted=bool(password)))
    available = carrier.capacity(cover)
    if len(data) > available:
        raise CapacityError(len(data), available)
    carrier.embed(cover, data, output)


def reveal(stego: Path, password: str | None) -> str:
    frame = carrier_for_file(stego).extract(stego)
    payload = frame.payload
    if frame.encrypted:
        if not password:
            raise PasswordRequiredError()
        payload = crypto.decrypt(payload, password)
    return payload.decode("utf-8", errors="replace")
