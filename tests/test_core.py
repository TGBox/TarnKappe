import wave
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from src.core import framing, service
from src.core.carriers import CARRIERS, carrier_for_file
from src.core.carriers.audio_lsb import AudioLsbCarrier
from src.core.carriers.image_lsb import ImageLsbCarrier, lsb_plane
from src.core.carriers.text_zero_width import TextZeroWidthCarrier
from src.core.errors import (
    CapacityError,
    CorruptMessageError,
    NoMessageFoundError,
    PasswordRequiredError,
    WrongPasswordError,
)

MESSAGE = "Treffen um 12 Uhr am Brunnen. Umlaute: äöüß 🔑"


@pytest.fixture
def png_cover(tmp_path: Path) -> Path:
    rng = np.random.default_rng(1)
    path = tmp_path / "cover.png"
    Image.fromarray(rng.integers(0, 256, (64, 80, 3), dtype=np.uint8)).save(path)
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
    ],
)
def test_round_trip(carrier, cover_name, password, request, tmp_path):
    cover: Path = request.getfixturevalue(cover_name)
    output = tmp_path / f"stego{carrier.output_suffix}"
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


def test_wrong_password(png_cover, tmp_path):
    output = tmp_path / "stego.png"
    service.hide(ImageLsbCarrier(), png_cover, output, MESSAGE, "richtig")
    with pytest.raises(WrongPasswordError):
        service.reveal(output, "falsch")


def test_password_required(png_cover, tmp_path):
    output = tmp_path / "stego.png"
    service.hide(ImageLsbCarrier(), png_cover, output, MESSAGE, "richtig")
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


def test_lsb_plane_has_image_size(png_cover):
    assert lsb_plane(png_cover).size == (80, 64)


def test_carrier_lookup_by_suffix():
    assert isinstance(carrier_for_file(Path("a.PNG")), ImageLsbCarrier)
    assert isinstance(carrier_for_file(Path("a.wav")), AudioLsbCarrier)
    assert len({c.key for c in CARRIERS}) == len(CARRIERS)
