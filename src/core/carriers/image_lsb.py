"""Hide data in the least significant bit of each RGB channel of a lossless image (PNG)."""

from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError

from src.core import framing
from src.core.bits import embed_lsb, extract_lsb
from src.core.errors import UnsupportedFileError

BITS_PER_PIXEL = 3


def _load_rgb_channels(path: Path) -> tuple[Image.Image, np.ndarray]:
    """Return the image (RGB or RGBA) and a flat uint8 array of its RGB channel values."""
    try:
        with Image.open(path) as source:
            image = source.convert("RGBA" if "A" in source.getbands() else "RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedFileError(path.name) from exc
    pixels = np.asarray(image, dtype=np.uint8)
    return image, pixels[..., :3].reshape(-1)


class ImageLsbCarrier:
    key = "image_lsb"
    label = "Bild (PNG, niedrigstes Bit)"
    cover_filter = "Bilder (*.png *.bmp *.jpg *.jpeg)"
    output_suffix = ".png"
    suffixes = (".png", ".bmp")

    def capacity(self, cover: Path) -> int:
        with Image.open(cover) as image:
            width, height = image.size
        return width * height * BITS_PER_PIXEL // 8

    def embed(self, cover: Path, data: bytes, output: Path) -> None:
        image, channels = _load_rgb_channels(cover)
        pixels = np.array(image, dtype=np.uint8)
        pixels[..., :3] = embed_lsb(channels, data).reshape(pixels[..., :3].shape)
        Image.fromarray(pixels, mode=image.mode).save(output, format="PNG")

    def extract(self, stego: Path) -> framing.Frame:
        _, channels = _load_rgb_channels(stego)
        length = framing.payload_length(extract_lsb(channels, framing.HEADER_SIZE))
        return framing.unpack(extract_lsb(channels, framing.frame_size(length)))


def lsb_plane(path: Path) -> Image.Image:
    """Black/white image of the lowest bit of every channel, to make hidden data visible."""
    _, channels = _load_rgb_channels(path)
    with Image.open(path) as image:
        width, height = image.size
    plane = (channels & 1).reshape(height, width, 3) * 255
    return Image.fromarray(plane.astype(np.uint8), mode="RGB")
