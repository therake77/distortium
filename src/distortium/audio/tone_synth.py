from __future__ import annotations

import math
from array import array
from typing import ClassVar

import pygame

from distortium.shared.config import Config


class ToneSynth:
    '''Tonos senoidales puros generados por código con ``pygame.mixer`` (sin archivos de audio).

    Cada sonido (una nota o un acorde) se genera una sola vez y se guarda; ``preload`` los prepara de
    antemano para que generarlos no frene un golpe. Las notas se piden en semitonos respecto de
    ``Config.TONE_BASE`` (La 440 Hz). Si no hay salida de audio (pruebas sin ventana, sin placa de
    sonido) todo funciona igual pero en silencio.

    Hay una instancia compartida (``shared``): todos los que suenan usan el mismo mezclador.
    '''

    DURATION : float = 0.45         # s de cada tono
    ATTACK : float = 0.006          # s de entrada (evita el "clic" de arrancar en seco)
    DECAY : float = 7.0             # caída exponencial por segundo: suena como un diapasón golpeado

    _shared : ClassVar[ToneSynth | None] = None

    enabled : bool
    rate : int
    channels : int
    volume : float
    _sounds : dict[tuple[int, ...], pygame.mixer.Sound]

    def __init__(self, volume : float = Config.TONE_VOLUME) -> None:
        self.volume = volume
        self._sounds = {}
        self.enabled = False
        self.rate, self.channels = 44100, 1
        if not Config.AUDIO_ENABLED:
            return
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
            settings = pygame.mixer.get_init()
        except pygame.error:
            return
        if settings is None or abs(settings[1]) != 16:
            return          # solo se generan muestras de 16 bits
        self.rate, _, self.channels = settings
        self.enabled = True

    @classmethod
    def shared(cls) -> ToneSynth:
        if cls._shared is None:
            cls._shared = cls()
        return cls._shared

    @staticmethod
    def frequency(semitones : int) -> float:
        return Config.TONE_BASE * 2 ** (semitones / 12)

    def preload(self, *chords : tuple[int, ...]) -> None:
        for chord in chords:
            self._sound(chord)

    def play(self, *semitones : int) -> None:
        '''Suena una nota (un semitono) o un acorde (varios a la vez).'''
        if not self.enabled or not semitones:
            return
        sound = self._sound(tuple(semitones))
        if sound is not None:
            sound.play()

    def _sound(self, chord : tuple[int, ...]) -> pygame.mixer.Sound | None:
        if not self.enabled:
            return None
        if chord not in self._sounds:
            self._sounds[chord] = self._build([ToneSynth.frequency(s) for s in chord])
        return self._sounds[chord]

    def _build(self, frequencies : list[float]) -> pygame.mixer.Sound:
        count = int(self.rate * self.DURATION)
        peak = 32767 * self.volume / len(frequencies)
        steps = [2 * math.pi * f / self.rate for f in frequencies]
        samples = array("h")
        for i in range(count):
            t = i / self.rate
            envelope = min(1.0, t / self.ATTACK) * math.exp(-self.DECAY * t)
            value = int(peak * envelope * sum(math.sin(step * i) for step in steps))
            samples.extend([value] * self.channels)
        return pygame.mixer.Sound(buffer=samples.tobytes())
