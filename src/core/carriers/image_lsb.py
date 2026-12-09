"""Hide data in the least significant bit of each RGB channel of a lossless image (PNG)."""

from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

from src.core import framing
from src.core.bits import embed_lsb, extract_framed_lsb, shuffled_order
from src.core.errors import UnsupportedFileError

BITS_PER_PIXEL = 3


def load_rgb(path: Path) -> Image.Image:
    """Open any Pillow-readable image as RGB or RGBA."""
    try:
        with Image.open(path) as source:
            return source.convert("RGBA" if "A" in source.getbands() else "RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedFileError(path.name) from exc


def rgb_channels(image: Image.Image) -> np.ndarray:
    """Flat uint8 array of all R, G and B values (alpha is ignored)."""
    return np.asarray(image, dtype=np.uint8)[..., :3].reshape(-1)


class ImageLsbCarrier:
    key = "image_lsb"
    label = "Bild: niedrigstes Bit (PNG)"
    description = (
        "Ändert das niedrigste Bit jedes Farbwerts um höchstens 1. Mit Passwort werden die "
        "Pixel in zufälliger Reihenfolge benutzt."
    )
    cover_filter = "Bilder (*.png *.bmp *.jpg *.jpeg)"
    output_suffix = ".png"
    suffixes = (".png", ".bmp")

    def capacity(self, cover: Path) -> int:
        width, height = load_rgb(cover).size
        return width * height * BITS_PER_PIXEL // 8

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        image = load_rgb(cover)
        channels = rgb_channels(image)
        pixels = np.array(image, dtype=np.uint8)
        stego = embed_lsb(channels, data, shuffled_order(channels.size, key))
        pixels[..., :3] = stego.reshape(pixels[..., :3].shape)
        Image.fromarray(pixels, mode=image.mode).save(output, format="PNG")

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame:
        channels = rgb_channels(load_rgb(stego))
        return framing.unpack(extract_framed_lsb(channels, shuffled_order(channels.size, key)))
