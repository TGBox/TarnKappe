import wave
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from src.core import analysis, framing, service
from src.core.carriers import CARRIERS, carriers_for_file
from src.core.carriers.append_eof import AppendEofCarrier
from src.core.carriers.audio_lsb import AudioLsbCarrier
from src.core.carriers.image_lsb import ImageLsbCarrier, rgb_channels
from src.core.carriers.jpeg_dct import JpegDctCarrier
from src.core.carriers.png_chunk import PngChunkCarrier
from src.core.carriers.text_zero_width import TextZeroWidthCarrier
from src.core.errors import (
    CapacityError,
    CorruptMessageError,
    NoMessageFoundError,
    PasswordRequiredError,
    WrongPasswordError,
)

MESSAGE = "Treffen um 12 Uhr am Brunnen. Umlaute: äöüß 🔑"


def _natural_image(height: int, width: int) -> np.ndarray:
    """Smooth gradients plus mild noise, closer to a photo than pure noise."""
    rng = np.random.default_rng(7)
    y, x = np.mgrid[0:height, 0:width]
    image = np.stack([(x * 0.7) % 256, (y * 1.0) % 256, ((x + y) * 0.4) % 256], axis=-1)
    return np.clip(image + rng.normal(0, 6, image.shape), 0, 255).astype(np.uint8)


@pytest.fixture
def png_cover(tmp_path: Path) -> Path:
    path = tmp_path / "cover.png"
    Image.fromarray(_natural_image(64, 80)).save(path)
    return path


@pytest.fixture
def large_png_cover(tmp_path: Path) -> Path:
    path = tmp_path / "large.png"
    Image.fromarray(_natural_image(240, 320)).save(path)
    return path


@pytest.fixture
def jpg_cover(tmp_path: Path) -> Path:
    path = tmp_path / "cover.jpg"
    Image.fromarray(_natural_image(240, 320)).save(path, quality=90)
    return path


@pytest.fixture
def rgba_cover(tmp_path: Path) -> Path:
    rng = np.random.default_rng(2)
    path = tmp_path / "cover_rgba.png"
    Image.fromarray(rng.integers(0, 256, (40, 40, 4), dtype=np.uint8), mode="RGBA").save(path)
    return path


@pytest.fixture
def wav_cover(tmp_path: Path) -> Path:
    path = tmp_path / "cover.wav"
    t = np.linspace(0, 1, 8000, endpoint=False)
    samples = (np.sin(2 * np.pi * 440 * t) * 12000).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        wav.writeframes(samples.tobytes())
    return path


@pytest.fixture
def txt_cover(tmp_path: Path) -> Path:
    path = tmp_path / "cover.txt"
    path.write_text("Liebe Grüße aus dem Urlaub, das Wetter ist herrlich.", encoding="utf-8")
    return path


@pytest.mark.parametrize("password", [None, "geheim"])
@pytest.mark.parametrize(
    ("carrier", "cover_name"),
    [
        (ImageLsbCarrier(), "png_cover"),
        (ImageLsbCarrier(), "rgba_cover"),
        (AudioLsbCarrier(), "wav_cover"),
        (TextZeroWidthCarrier(), "txt_cover"),
        (PngChunkCarrier(), "png_cover"),
        (PngChunkCarrier(), "jpg_cover"),
        (JpegDctCarrier(), "jpg_cover"),
        (JpegDctCarrier(), "large_png_cover"),
        (AppendEofCarrier(), "jpg_cover"),
        (AppendEofCarrier(), "wav_cover"),
    ],
)
def test_round_trip(carrier, cover_name, password, request, tmp_path):
    cover: Path = request.getfixturevalue(cover_name)
    output = tmp_path / f"stego{carrier.output_suffix or cover.suffix}"
    service.hide(carrier, cover, output, MESSAGE, password)
    assert service.reveal(output, password) == MESSAGE


def test_image_change_is_invisible(png_cover, tmp_path):
    output = tmp_path / "stego.png"
    service.hide(ImageLsbCarrier(), png_cover, output, MESSAGE, None)
    before = np.asarray(Image.open(png_cover), dtype=np.int16)
    after = np.asarray(Image.open(output), dtype=np.int16)
    assert np.abs(before - after).max() <= 1


def test_text_looks_unchanged(txt_cover, tmp_path):
    output = tmp_path / "stego.txt"
    service.hide(TextZeroWidthCarrier(), txt_cover, output, MESSAGE, None)
    visible = output.read_text(encoding="utf-8").replace("\u200b", "").replace("\u200c", "")
    assert visible == txt_cover.read_text(encoding="utf-8")


def test_wrong_password_finds_nothing_in_scattered_pixels(png_cover, tmp_path):
    output = tmp_path / "stego.png"
    service.hide(ImageLsbCarrier(), png_cover, output, MESSAGE, "richtig")
    with pytest.raises(NoMessageFoundError):
        service.reveal(output, "falsch")
    with pytest.raises(NoMessageFoundError):
        service.reveal(output, None)


def test_wrong_password_on_unscattered_carrier(png_cover, tmp_path):
    output = tmp_path / "stego.png"
    service.hide(PngChunkCarrier(), png_cover, output, MESSAGE, "richtig")
    with pytest.raises(WrongPasswordError):
        service.reveal(output, "falsch")
    with pytest.raises(PasswordRequiredError):
        service.reveal(output, None)


def test_capacity_error(tmp_path):
    cover = tmp_path / "tiny.png"
    Image.new("RGB", (4, 4)).save(cover)
    with pytest.raises(CapacityError):
        service.hide(ImageLsbCarrier(), cover, tmp_path / "out.png", MESSAGE, None)


@pytest.mark.parametrize("cover_name", ["png_cover", "wav_cover", "txt_cover"])
def test_no_message_in_clean_file(cover_name, request):
    with pytest.raises(NoMessageFoundError):
        service.reveal(request.getfixturevalue(cover_name), None)


def test_corrupted_frame_is_detected():
    data = bytearray(framing.pack(framing.Frame(payload=b"hallo", encrypted=False)))
    data[-6] ^= 0xFF
    with pytest.raises(CorruptMessageError):
        framing.unpack(bytes(data))


def test_carrier_lookup_by_suffix():
    assert isinstance(carriers_for_file(Path("a.PNG"))[0], ImageLsbCarrier)
    assert isinstance(carriers_for_file(Path("a.wav"))[0], AudioLsbCarrier)
    assert isinstance(carriers_for_file(Path("a.pdf"))[0], AppendEofCarrier)
    assert len({c.key for c in CARRIERS}) == len(CARRIERS)


def test_password_scatters_bits(png_cover, tmp_path):
    """With a password the first pixels are no longer the frame, so the order differs."""
    plain, scattered = tmp_path / "plain.png", tmp_path / "scattered.png"
    service.hide(ImageLsbCarrier(), png_cover, plain, MESSAGE, None)
    service.hide(ImageLsbCarrier(), png_cover, scattered, MESSAGE, "geheim")
    first_bits = rgb_channels(Image.open(scattered).convert("RGB"))[:24] & 1
    magic_bits = np.unpackbits(np.frombuffer(framing.MAGIC, dtype=np.uint8))
    assert not np.array_equal(first_bits, magic_bits)
    assert analysis.signature_scan(scattered) == []
    assert len(analysis.signature_scan(plain)) == 1


def test_jpeg_survives_recompression(jpg_cover, tmp_path):
    stego, recompressed = tmp_path / "stego.jpg", tmp_path / "again.jpg"
    service.hide(JpegDctCarrier(), jpg_cover, stego, "Kurz und geheim", "pw")
    Image.open(stego).save(recompressed, quality=75)
    assert service.reveal(recompressed, "pw") == "Kurz und geheim"


def test_png_chunk_keeps_pixels(png_cover, tmp_path):
    output = tmp_path / "stego.png"
    service.hide(PngChunkCarrier(), png_cover, output, MESSAGE, None)
    assert np.array_equal(np.asarray(Image.open(png_cover)), np.asarray(Image.open(output)))


def test_chi_square_detects_sequential_but_not_scattered(large_png_cover, tmp_path):
    message = "x" * 3000
    sequential, scattered = tmp_path / "seq.png", tmp_path / "rnd.png"
    service.hide(ImageLsbCarrier(), large_png_cover, sequential, message, None)
    service.hide(ImageLsbCarrier(), large_png_cover, scattered, message, "pw")
    assert analysis.chi_square_curve(large_png_cover)[0][1] < 0.5
    assert analysis.chi_square_curve(sequential)[0][1] > 0.95
    assert analysis.chi_square_curve(scattered)[0][1] < 0.5


def test_analysis_report(png_cover):
    report = analysis.analyze_image(png_cover)
    assert report.plane.size == (80, 64)
    assert report.histogram.sum() == 80 * 64 * 3
    assert report.verdict()
