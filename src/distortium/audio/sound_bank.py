from __future__ import annotations

import math
from array import array
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

import pygame

from distortium.audio.tone_synth import ToneSynth
from distortium.shared.config import Config


class SoundCue(StrEnum):
    '''Identificadores de efectos sonoros sintetizados por código.'''

    GOLDEN_CHIME = "golden_chime"
    RED_DISSONANCE = "red_dissonance"
    CLEAN_HIT = "clean_hit"
    DULL_HIT = "dull_hit"
    WAVE_CAST = "wave_cast"
    TUNED_WAVE = "tuned_wave"
    CHORD = "chord"
    HURT = "hurt"
    DODGE = "dodge"
    VICTORY = "victory"
    HARMONY_READY = "harmony_ready"
    JUMP = "jump"
    LAND = "land"
    STEP = "step"
    UI_MOVE = "ui_move"
    UI_ACCEPT = "ui_accept"


@dataclass(frozen=True)
class _CueSpec:
    semitones: tuple[float, ...]
    world_detuned: bool
    duration: float
    attack: float
    decay: float
    gain: float = 1.0


class SoundBank:
    '''Banco de efectos sintetizados sobre ``ToneSynth``.

    Mantiene la regla de afinación del mundo: los sonidos del mundo distorsionado suenan
    ``WORLD_DETUNE_CENTS`` (−50 cents) por debajo de La 440, mientras que el diapasón y los
    avisos dorados suenan afinados. Si el audio está deshabilitado, toda llamada es segura
    y silenciosa.
    '''

    SPECS: ClassVar[dict[SoundCue, _CueSpec]] = {
        SoundCue.GOLDEN_CHIME: _CueSpec((12.0, 19.0, 24.0), False, 0.55, 0.004, 5.5, 0.9),
        SoundCue.RED_DISSONANCE: _CueSpec((-12.0, -11.0, -6.0), True, 0.34, 0.006, 8.5, 0.95),
        SoundCue.CLEAN_HIT: _CueSpec((0.0, 12.0), False, 0.22, 0.003, 14.0, 0.95),
        SoundCue.DULL_HIT: _CueSpec((-14.0, -13.5), True, 0.18, 0.005, 18.0, 0.8),
        SoundCue.WAVE_CAST: _CueSpec((0.0, 7.0, 12.0), False, 0.42, 0.008, 6.5, 0.9),
        SoundCue.TUNED_WAVE: _CueSpec((0.0, 7.0, 12.0, 16.0), False, 0.58, 0.005, 4.8, 0.95),
        SoundCue.CHORD: _CueSpec((0.0, 4.0, 7.0, 12.0), False, 0.50, 0.006, 6.0, 1.0),
        SoundCue.HURT: _CueSpec((-17.0, -16.0, -10.0), True, 0.26, 0.003, 12.0, 0.9),
        SoundCue.DODGE: _CueSpec((5.0, 10.0), False, 0.14, 0.003, 20.0, 0.5),
        SoundCue.VICTORY: _CueSpec((0.0, 4.0, 7.0, 12.0, 16.0, 19.0), False, 1.1, 0.01, 2.6, 1.0),
        SoundCue.HARMONY_READY: _CueSpec((12.0, 16.0, 19.0), False, 0.35, 0.004, 7.0, 0.8),
        SoundCue.JUMP: _CueSpec((-2.0, 5.0), True, 0.12, 0.004, 22.0, 0.55),
        SoundCue.LAND: _CueSpec((-19.0, -15.0), True, 0.14, 0.003, 24.0, 0.7),
        SoundCue.STEP: _CueSpec((-22.0,), True, 0.07, 0.002, 36.0, 0.45),
        SoundCue.UI_MOVE: _CueSpec((7.0,), False, 0.10, 0.004, 26.0, 0.5),
        SoundCue.UI_ACCEPT: _CueSpec((0.0, 12.0), False, 0.28, 0.005, 10.0, 0.75),
    }

    _shared: ClassVar[SoundBank | None] = None

    synth: ToneSynth
    world_cents: float
    _cues: dict[str, pygame.mixer.Sound]
    _world_notes: dict[tuple[float, ...], pygame.mixer.Sound]

    def __init__(self, synth: ToneSynth | None = None, world_cents: float = Config.WORLD_DETUNE_CENTS) -> None:
        self.synth = synth if synth is not None else ToneSynth.shared()
        self.world_cents = world_cents
        self._cues = {}
        self._world_notes = {}

    @classmethod
    def shared(cls) -> SoundBank:
        if cls._shared is None:
            cls._shared = cls()
        return cls._shared

    @property
    def enabled(self) -> bool:
        return self.synth.enabled

    @staticmethod
    def tuned_frequency(semitones: float) -> float:
        return Config.TONE_BASE * (2 ** (semitones / 12.0))

    def world_frequency(self, semitones: float) -> float:
        return Config.TONE_BASE * (2 ** (semitones / 12.0)) * (2 ** (self.world_cents / 1200.0))

    def frequencies_for(self, cue: str | SoundCue) -> tuple[float, ...]:
        spec = self.SPECS[SoundCue(cue)]
        fn = self.world_frequency if spec.world_detuned else self.tuned_frequency
        return tuple(fn(semi) for semi in spec.semitones)

    def preload(self, *cues: str | SoundCue) -> None:
        if not self.enabled:
            return
        targets = tuple(SoundCue(cue) for cue in cues) if cues else tuple(SoundCue)
        for cue in targets:
            self._cue_sound(cue)

    def play(self, cue: str | SoundCue) -> bool:
        resolved = SoundCue(cue)
        if not self.enabled:
            return False
        sound = self._cue_sound(resolved)
        if sound is None:
            return False
        sound.play()
        return True

    def play_note(self, *semitones: int) -> bool:
        if not self.enabled or not semitones:
            return False
        self.synth.play(*semitones)
        return True

    def play_world_note(self, *semitones: float) -> bool:
        if not self.enabled or not semitones:
            return False
        key = tuple(semitones)
        sound = self._world_notes.get(key)
        if sound is None:
            spec = _CueSpec(key, True, self.synth.DURATION, self.synth.ATTACK, self.synth.DECAY)
            sound = self._build(tuple(self.world_frequency(s) for s in key), spec)
            self._world_notes[key] = sound
        sound.play()
        return True

    def _cue_sound(self, cue: SoundCue) -> pygame.mixer.Sound | None:
        if not self.enabled:
            return None
        key = str(cue)
        if key not in self._cues:
            spec = self.SPECS[cue]
            self._cues[key] = self._build(self.frequencies_for(cue), spec)
        return self._cues[key]

    def _build(self, frequencies: tuple[float, ...], spec: _CueSpec) -> pygame.mixer.Sound:
        rate = self.synth.rate
        channels = self.synth.channels
        count = max(1, int(rate * spec.duration))
        peak = 32767 * self.synth.volume * spec.gain / max(1, len(frequencies))
        steps = [2.0 * math.pi * freq / rate for freq in frequencies]
        samples = array("h")
        for index in range(count):
            t = index / rate
            envelope = min(1.0, t / max(1e-5, spec.attack)) * math.exp(-spec.decay * t)
            raw = int(peak * envelope * sum(math.sin(step * index) for step in steps))
            clamped = max(-32767, min(32767, raw))
            samples.extend([clamped] * channels)
        return pygame.mixer.Sound(buffer=samples.tobytes())
