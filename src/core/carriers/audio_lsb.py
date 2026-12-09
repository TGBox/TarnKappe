"""Hide data in the least significant bit of each sample of a 16-bit PCM WAV file."""

import wave
from pathlib import Path

import numpy as np

from src.core import framing
from src.core.bits import embed_lsb, extract_framed_lsb, shuffled_order
from src.core.errors import UnsupportedFileError


def _read_samples(path: Path) -> tuple[tuple, np.ndarray]:
    try:
        with wave.open(str(path), "rb") as wav:
            params = wav.getparams()
            frames = wav.readframes(params.nframes)
    except (wave.Error, EOFError) as exc:
        raise UnsupportedFileError(f"{path.name} ist keine gültige WAV-Datei") from exc
    if params.sampwidth != 2:
        raise UnsupportedFileError("nur 16-Bit-PCM-WAV wird unterstützt")
    return params, np.frombuffer(frames, dtype="<i2").view(np.uint16)


class AudioLsbCarrier:
    key = "audio_lsb"
    label = "Audio: niedrigstes Bit (WAV 16 Bit)"
    description = (
        "Ändert das niedrigste Bit jedes Samples, unhörbar leise. Mit Passwort in zufälliger "
        "Reihenfolge."
    )
    cover_filter = "WAV-Dateien (*.wav)"
    output_suffix = ".wav"
    suffixes = (".wav",)

    def capacity(self, cover: Path) -> int:
        _, samples = _read_samples(cover)
        return samples.size // 8

    def embed(self, cover: Path, data: bytes, output: Path, key: bytes | None) -> None:
        params, samples = _read_samples(cover)
        stego = embed_lsb(samples, data, shuffled_order(samples.size, key))
        with wave.open(str(output), "wb") as wav:
            wav.setparams(params)
            wav.writeframes(stego.astype("<u2").tobytes())

    def extract(self, stego: Path, key: bytes | None) -> framing.Frame:
        _, samples = _read_samples(stego)
        return framing.unpack(extract_framed_lsb(samples, shuffled_order(samples.size, key)))
