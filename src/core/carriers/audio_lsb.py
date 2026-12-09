"""Hide data in the least significant bit of each sample of a 16-bit PCM WAV file."""

import wave
from pathlib import Path

import numpy as np

from src.core import framing
from src.core.bits import embed_lsb, extract_lsb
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
    label = "Audio (WAV 16 Bit, niedrigstes Bit)"
    cover_filter = "WAV-Dateien (*.wav)"
    output_suffix = ".wav"
    suffixes = (".wav",)

    def capacity(self, cover: Path) -> int:
        _, samples = _read_samples(cover)
        return samples.size // 8

    def embed(self, cover: Path, data: bytes, output: Path) -> None:
        params, samples = _read_samples(cover)
        stego = embed_lsb(samples, data)
        with wave.open(str(output), "wb") as wav:
            wav.setparams(params)
            wav.writeframes(stego.astype("<u2").tobytes())

    def extract(self, stego: Path) -> framing.Frame:
        _, samples = _read_samples(stego)
        length = framing.payload_length(extract_lsb(samples, framing.HEADER_SIZE))
        return framing.unpack(extract_lsb(samples, framing.frame_size(length)))
