"""Hide data in the DCT coefficients of a JPEG image (quantization index modulation).

JPEG stores 8x8 pixel blocks as DCT coefficients (frequencies). We compute the same DCT on the
brightness channel, snap a few mid-frequency coefficients to a coarse grid whose even/odd
position encodes one bit, and save the result as JPEG. Because the grid step is much larger
than the rounding JPEG applies at high quality, the bits survive the compression. Each bit is
written several times and read back by majority vote to fix the few that flip.
"""

from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

from src.core import framing
from src.core.bits import bits_to_bytes, bytes_to_bits, shuffled_order
from src.core.errors import NoMessageFoundError, UnsupportedFileError

BLOCK = 8
# Mid-frequency coefficients: robust against compression, hardly visible.
COEFFICIENTS = ((1, 2), (2, 1), (2, 2), (3, 1), (1, 3))
STEP = 24.0
REPEAT = 3
JPEG_QUALITY = 95


def _dct_matrix() -> np.ndarray:
    n = np.arange(BLOCK)
    matrix = np.cos(np.pi * (2 * n[None, :] + 1) * n[:, None] / (2 * BLOCK))
    matrix[0] *= np.sqrt(1 / BLOCK)
    matrix[1:] *= np.sqrt(2 / BLOCK)
    return matrix


DCT = _dct_matrix()


def _load_ycbcr(path: Path) -> np.ndarray:
    try:
        with Image.open(path) as image:
            return np.asarray(image.convert("YCbCr"), dtype=np.float64).copy()
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedFileError(path.name) from exc


def _blocks(luma: np.ndarray) -> np.ndarray:
    """DCT coefficients of all full 8x8 blocks, shape (rows, cols, 8, 8)."""
    rows, cols = luma.shape[0] // BLOCK, luma.shape[1] // BLOCK
    tiles = luma[: rows * BLOCK, : cols * BLOCK].reshape(rows, BLOCK, cols, BLOCK)
    tiles = tiles.transpose(0, 2, 1, 3) - 128
    return DCT @ tiles @ DCT.T


def _slots(coefficients: np.ndarray) -> np.ndarray:
    """View the chosen coefficients of every block as one flat vector of slots."""
    return np.stack([coefficients[:, :, u, v] for u, v in COEFFICIENTS], axis=-1).reshape(-1)


def _slot_count(path: Path) -> int:
    with Image.open(path) as image:
        width, height = image.size
    return (height // BLOCK) * (width // BLOCK) * len(COEFFICIENTS)


class JpegDctCarrier:
    key = "jpeg_dct"
    label = "Bild: JPEG-DCT-Koeffizienten"
    description = (
        "Versteckt die Bits in den Frequenzen der 8×8-Blöcke und speichert als JPEG. "
        "Übersteht leichte Neukomprimierung, fasst aber wenig."
    )
    cover_filter = "Bilder (*.jpg *.jpeg *.png *.bmp)"
    output_suffix = ".jpg"
    suffixes = (".jpg", ".jpeg")

    def capacity(self, cover: Path) -> int:
        try:
            return _slot_count(cover) // REPEAT // 8
        except (UnidentifiedImageError, OSError) as exc:
            raise UnsupportedFileError(cover.name) from exc

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        ycbcr = _load_ycbcr(cover)
        luma = ycbcr[..., 0]
        coefficients = _blocks(luma)
        slots = _slots(coefficients)
        bits = np.repeat(bytes_to_bits(data), REPEAT)
        order = shuffled_order(slots.size, key)
        positions = np.arange(bits.size) if order is None else order[: bits.size]

        # Snap each chosen coefficient to the nearest grid point with the right parity.
        scaled = slots[positions] / STEP
        index = np.round(scaled)
        wrong = (index.astype(np.int64) & 1) != bits
        index[wrong] += np.where(scaled[wrong] >= index[wrong], 1, -1)
        slots[positions] = index * STEP

        rows, cols = coefficients.shape[:2]
        new_slots = slots.reshape(rows, cols, len(COEFFICIENTS))
        for i, (u, v) in enumerate(COEFFICIENTS):
            coefficients[:, :, u, v] = new_slots[..., i]
        tiles = DCT.T @ coefficients @ DCT + 128
        luma[: rows * BLOCK, : cols * BLOCK] = tiles.transpose(0, 2, 1, 3).reshape(
            rows * BLOCK, cols * BLOCK
        )
        ycbcr[..., 0] = np.clip(np.round(luma), 0, 255)
        image = Image.fromarray(ycbcr.astype(np.uint8), mode="YCbCr").convert("RGB")
        image.save(output, format="JPEG", quality=JPEG_QUALITY, subsampling=0)

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame:
        slots = _slots(_blocks(_load_ycbcr(stego)[..., 0]))
        order = shuffled_order(slots.size, key)
        if order is not None:
            slots = slots[order]
        usable = slots.size // (REPEAT * 8) * (REPEAT * 8)
        if usable == 0:
            raise NoMessageFoundError()
        raw = (np.round(slots[:usable] / STEP).astype(np.int64) & 1).reshape(-1, REPEAT)
        bits = (raw.sum(axis=1) * 2 > REPEAT).astype(np.uint8)
        return framing.unpack(bits_to_bytes(bits))
