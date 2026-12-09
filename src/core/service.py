"""High-level hide/reveal API used by the GUI."""

import hashlib
from pathlib import Path

from src.core import crypto, framing
from src.core.carriers import Carrier, carriers_for_file
from src.core.errors import (
    CapacityError,
    CorruptMessageError,
    NoMessageFoundError,
    PasswordRequiredError,
    TarnKappeError,
    UnsupportedFileError,
)


def order_key(password: str | None) -> bytes | None:
    """Key that scatters the data over the carrier; None keeps the sequential order."""
    if not password:
        return None
    return hashlib.sha256(password.encode("utf-8")).digest()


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
    carrier.embed(cover, data, output, order_key(password))


def find_frame(stego: Path, password: str | None) -> tuple[Carrier, framing.Frame]:
    """Try every plausible carrier, scattered order first, then sequential order."""
    keys = [order_key(password), None] if password else [None]
    error: TarnKappeError = NoMessageFoundError()
    for carrier in carriers_for_file(stego):
        for key in keys:
            try:
                return carrier, carrier.extract(stego, key)
            except NoMessageFoundError:
                continue
            except (CorruptMessageError, UnsupportedFileError) as exc:
                error = exc
    raise error


def reveal(stego: Path, password: str | None) -> str:
    _, frame = find_frame(stego, password)
    payload = frame.payload
    if frame.encrypted:
        if not password:
            raise PasswordRequiredError()
        payload = crypto.decrypt(payload, password)
    return payload.decode("utf-8", errors="replace")
