from __future__ import annotations

from pathlib import Path
from typing import Protocol, override

import pygame

from distortium.shared.config import Config


class MusicBackend(Protocol):
    '''Lo que ``MusicPlayer`` necesita de quien reproduce de verdad (patrón Adapter): así las pruebas
    pueden pasar uno falso y el juego no depende de ``pygame.mixer.music`` en todos lados.'''

    def load(self, path : Path) -> None: ...
    def play(self, start : float, fade_ms : int) -> None: ...
    def get_pos(self) -> int: ...
    def set_volume(self, volume : float) -> None: ...
    def stop(self) -> None: ...


class PygameMusicBackend(MusicBackend):
    '''El reproductor real: ``pygame.mixer.music`` (un solo tema a la vez, leído del disco por partes).'''

    @override
    def load(self, path : Path) -> None:
        pygame.mixer.music.load(str(path))

    @override
    def play(self, start : float, fade_ms : int) -> None:
        pygame.mixer.music.play(start=start, fade_ms=fade_ms)

    @override
    def get_pos(self) -> int:
        return pygame.mixer.music.get_pos()

    @override
    def set_volume(self, volume : float) -> None:
        pygame.mixer.music.set_volume(volume)

    @override
    def stop(self) -> None:
        pygame.mixer.music.stop()


class SilentMusicBackend(MusicBackend):
    '''Un reproductor que no suena (patrón Null Object): sin audio, sin archivo o si algo falló. Así
    ``MusicPlayer`` y quienes lo usan nunca preguntan si hay música.'''

    @override
    def load(self, path : Path) -> None:
        pass

    @override
    def play(self, start : float, fade_ms : int) -> None:
        pass

    @override
    def get_pos(self) -> int:
        return 0

    @override
    def set_volume(self, volume : float) -> None:
        pass

    @override
    def stop(self) -> None:
        pass


class MusicPlayer:
    '''La música de fondo (patrón Facade sobre un ``MusicBackend``).

    - ``start``: empieza el tema (``Config.MUSIC_TRACK``). Suena en bucle de 0:00 a ``MUSIC_LOOP_END``;
      el último ``MUSIC_LOOP_FADE`` s se apaga y vuelve al principio con un fundido de entrada.
    - ``duck`` / ``restore``: baja el volumen a ``MUSIC_DUCK_FACTOR`` (la pausa, las viñetas) y lo devuelve.
    - ``update``: lo llama ``Game`` una vez por frame, con el tiempo real (la música no se congela con el
      *hit stop* ni con la pausa).

    Lo crea ``Game`` (``create``) y lo comparte ``GameFlow`` (``flow.music``): siempre existe. Sin audio
    o sin el archivo usa ``SilentMusicBackend`` y todo sigue igual pero en silencio; si el reproductor
    falla al empezar, pasa a ese mismo silencio.
    '''

    backend : MusicBackend
    track : Path
    ducked : bool
    _fading : bool

    def __init__(self, backend : MusicBackend, track : Path) -> None:
        self.backend = backend
        self.track = track
        self.ducked = False
        self._fading = False

    @classmethod
    def create(cls, assets_dir : Path) -> MusicPlayer:
        '''El reproductor del juego: el real si hay audio y existe el tema; si no, uno en silencio.'''
        track = assets_dir / Config.MUSIC_TRACK
        if not Config.AUDIO_ENABLED or not track.is_file():
            return cls.silent()
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
        except pygame.error:
            return cls.silent(track)
        return cls(PygameMusicBackend(), track)

    @classmethod
    def silent(cls, track : Path | None = None) -> MusicPlayer:
        return cls(SilentMusicBackend(), track if track is not None else Path())

    @property
    def enabled(self) -> bool:
        '''¿Suena de verdad?'''
        return not isinstance(self.backend, SilentMusicBackend)

    def start(self) -> None:
        try:
            self.backend.load(self.track)
            self.backend.set_volume(self._volume())
            self.backend.play(0.0, 0)
        except pygame.error:
            self.backend = SilentMusicBackend()

    def update(self, dt : float) -> None:
        position = self.backend.get_pos() / 1000.0
        if position >= Config.MUSIC_LOOP_END:
            self._fading = False
            self.backend.set_volume(self._volume())
            self.backend.play(0.0, int(Config.MUSIC_LOOP_FADE * 1000))
            return
        remaining = Config.MUSIC_LOOP_END - position
        self._fading = remaining < Config.MUSIC_LOOP_FADE
        if self._fading:
            self.backend.set_volume(self._volume() * max(remaining, 0.0) / Config.MUSIC_LOOP_FADE)

    def duck(self) -> None:
        self.ducked = True
        self._apply()

    def restore(self) -> None:
        self.ducked = False
        self._apply()

    def stop(self) -> None:
        self.backend.stop()

    def _volume(self) -> float:
        return Config.MUSIC_VOLUME * (Config.MUSIC_DUCK_FACTOR if self.ducked else 1.0)

    def _apply(self) -> None:
        if not self._fading:
            self.backend.set_volume(self._volume())
