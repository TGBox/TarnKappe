"""Steganalysis: tools to detect hidden data, including our own.

- lsb_plane: makes the lowest bit of every colour value visible.
- chi_square_curve: the classic Westfeld/Pfitzmann attack on sequential LSB embedding.
- pair_histogram: the value histogram the chi-square test is built on.
- signature_scan: looks for TarnKappe's own frame marker with every carrier.
"""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from src.core.carriers import CARRIERS
from src.core.carriers.image_lsb import load_rgb, rgb_channels
from src.core.errors import TarnKappeError


def lsb_plane(path: Path) -> Image.Image:
    """Black/white image of the lowest bit of every channel (white = 1)."""
    image = load_rgb(path)
    width, height = image.size
    plane = (rgb_channels(image) & 1).reshape(height, width, 3) * 255
    return Image.fromarray(plane.astype(np.uint8), mode="RGB")


def pair_histogram(path: Path) -> np.ndarray:
    """Counts of the 256 possible colour values over all RGB channels."""
    return np.bincount(rgb_channels(load_rgb(path)), minlength=256)


def _chi_square_cdf(statistic: float, dof: int) -> float:
    """Chi-square CDF via the Wilson-Hilferty normal approximation (good for dof > 30)."""
    if statistic <= 0:
        return 0.0
    h = 2 / (9 * dof)
    z = ((statistic / dof) ** (1 / 3) - (1 - h)) / math.sqrt(h)
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def embedding_probability(values: np.ndarray) -> float:
    """Probability that the LSBs of `values` were overwritten with random-looking data.

    LSB embedding equalizes the counts of each value pair (2k, 2k+1). The chi-square
    statistic measures how far the observed counts are from that equalized state; a small
    distance means "probably embedded".
    """
    histogram = np.bincount(values, minlength=256).astype(np.float64)
    even, odd = histogram[0::2], histogram[1::2]
    expected = (even + odd) / 2
    used = expected > 4  # the test is unreliable for tiny counts
    dof = int(used.sum()) - 1
    if dof < 1:
        return 0.0
    statistic = float((((even - expected) ** 2)[used] / expected[used]).sum())
    return 1.0 - _chi_square_cdf(statistic, dof)


def chi_square_curve(path: Path, steps: int = 50) -> list[tuple[float, float]]:
    """(percent of the image read from the top, embedding probability) points.

    Classic cumulative attack: the test grows its sample from the first pixel on. While the
    sample lies inside sequentially embedded data the probability stays near 1; it falls once
    enough untouched pixels are included. Data in scattered order (password) stays hidden.
    """
    values = rgb_channels(load_rgb(path))
    return [
        (100 * step / steps, embedding_probability(values[: values.size * step // steps]))
        for step in range(1, steps + 1)
    ]


@dataclass(frozen=True)
class SignatureHit:
    carrier_label: str
    encrypted: bool
    payload_size: int


def signature_scan(path: Path) -> list[SignatureHit]:
    """Try every carrier without a key. Shows how a fixed marker betrays a hidden message."""
    hits = []
    for carrier in CARRIERS:
        try:
            frame = carrier.extract(path, None)
        except (TarnKappeError, OSError, ValueError):
            continue
        hits.append(SignatureHit(carrier.label, frame.encrypted, len(frame.payload)))
    return hits


@dataclass(frozen=True)
class Report:
    curve: list[tuple[float, float]]
    histogram: np.ndarray
    plane: Image.Image
    signatures: list[SignatureHit]

    def verdict(self) -> str:
        """German summary for the GUI."""
        lines = []
        if self.signatures:
            names = ", ".join(hit.carrier_label for hit in self.signatures)
            lines.append(f"TarnKappe-Kennung gefunden mit: {names}.")
        if self.curve[0][1] > 0.95:
            end = next((percent for percent, p in self.curve if p < 0.5), 100.0)
            lines.append(
                "Chi-Quadrat: sehr wahrscheinlich LSB-Daten ab dem Bildanfang. Die Kurve fällt "
                f"bei ca. {end:.0f} % unter 50 % (grobe Obergrenze für das Ende der Daten)."
            )
        else:
            lines.append(
                "Chi-Quadrat: keine Auffälligkeit. Entweder ist nichts versteckt, oder die Daten "
                "sind zufällig verteilt (Passwort) bzw. nicht in den Pixel-LSBs."
            )
        return "\n".join(lines)


def analyze_image(path: Path) -> Report:
    return Report(
        curve=chi_square_curve(path),
        histogram=pair_histogram(path),
        plane=lsb_plane(path),
        signatures=signature_scan(path),
    )
