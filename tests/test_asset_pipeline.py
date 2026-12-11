from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import pygame
import pytest

from distortium.tools.asset_import.keyers import LumaKeyer
from distortium.tools.audio_import.cli import AudioClip, AudioImportCli


def _tone(path : Path) -> Path:
    with wave.open(str(path), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(22050)
        silence = b"\x00\x00\x00\x00" * 11025
        tone = b"\xff\x3f\xff\x3f\x00\xc0\x00\xc0" * 11025
        file.writeframes(silence + tone)
    return path


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg no está instalado")
def test_audio_import_trims_silence_and_limits_duration(tmp_path : Path) -> None:
    source = _tone(tmp_path / "tono.wav")
    destination = tmp_path / "tono.ogg"
    AudioImportCli.main([str(source), str(destination), "--max", "0.4"])
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=channels,sample_rate:format=duration",
         "-of", "default=nw=1", str(destination)], check=False, capture_output=True, text=True).stdout
    values = dict(line.split("=") for line in probe.split())
    assert values["channels"] == "1"
    assert int(values["sample_rate"]) == AudioClip.SAMPLE_RATE
    assert 0.3 < float(values["duration"]) <= 0.45


def test_audio_import_filters_follow_the_clip() -> None:
    chain = AudioClip(start=2.0, max_duration=1.0).filters()
    assert chain.startswith("atrim=start=2.0,silenceremove")
    assert "atrim=duration=1.0" in chain and "loudnorm" in chain


def test_luma_keyer_turns_luminance_into_white_alpha() -> None:
    source = pygame.Surface((3, 1))
    source.set_at((0, 0), (0, 0, 0))
    source.set_at((1, 0), (128, 128, 128))
    source.set_at((2, 0), (255, 255, 255))
    keyed = LumaKeyer().key(source).base
    assert keyed.get_at((0, 0)).a == 0
    assert 100 < keyed.get_at((1, 0)).a < 160
    assert keyed.get_at((2, 0)) == (255, 255, 255, 255)


def test_luma_keyer_levels_raise_a_grey_to_opaque() -> None:
    source = pygame.Surface((1, 1))
    source.set_at((0, 0), (190, 190, 190))
    assert LumaKeyer((20, 200)).key(source).base.get_at((0, 0)).a > 240
