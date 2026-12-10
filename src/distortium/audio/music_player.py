from pathlib import Path
from typing import Protocol, override

import pygame

from distortium.shared.config import Config


class MusicBackend(Protocol):
    def load(self, path: Path) -> None: ...
    def play(self, start: float, fade_ms: int) -> None: ...
    def get_pos(self) -> int: ...
    def set_volume(self, volume: float) -> None: ...
    def stop(self) -> None: ...


class PygameMusicBackend(MusicBackend):
    @override
    def load(self, path: Path) -> None:
        pygame.mixer.music.load(str(path))

    @override
    def play(self, start: float, fade_ms: int) -> None:
        pygame.mixer.music.play(start=start, fade_ms=fade_ms)

    @override
    def get_pos(self) -> int:
        return pygame.mixer.music.get_pos()

    @override
    def set_volume(self, volume: float) -> None:
        pygame.mixer.music.set_volume(volume)

    @override
    def stop(self) -> None:
        pygame.mixer.music.stop()


class MusicPlayer:
    '''Música de fondo en bucle de 0:00 a ``Config.MUSIC_LOOP_END`` con ducking (fachada sobre ``MusicBackend``).'''

    _backend : MusicBackend | None
    _track : Path
    _ducked : bool
    _fading : bool

    def __init__(self, backend : MusicBackend | None, track : Path) -> None:
        self._backend = backend
        self._track = track
        self._ducked = False
        self._fading = False

    @classmethod
    def create(cls, assets_dir : Path) -> "MusicPlayer":
        track = assets_dir / Config.MUSIC_TRACK
        if not Config.AUDIO_ENABLED or not track.is_file():
            return cls(None, track)
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
        except pygame.error:
            return cls(None, track)
        return cls(PygameMusicBackend(), track)

    @property
    def enabled(self) -> bool:
        return self._backend is not None

    def start(self) -> None:
        if self._backend is None:
            return
        try:
            self._backend.load(self._track)
            self._backend.set_volume(self._volume())
            self._backend.play(0.0, 0)
        except pygame.error:
            self._backend = None

    def update(self, dt : float) -> None:
        if self._backend is None:
            return
        position = self._backend.get_pos() / 1000.0
        if position >= Config.MUSIC_LOOP_END:
            self._fading = False
            self._backend.set_volume(self._volume())
            self._backend.play(0.0, int(Config.MUSIC_LOOP_FADE * 1000))
            return
        remaining = Config.MUSIC_LOOP_END - position
        self._fading = remaining < Config.MUSIC_LOOP_FADE
        if self._fading:
            self._backend.set_volume(self._volume() * max(remaining, 0.0) / Config.MUSIC_LOOP_FADE)

    def duck(self) -> None:
        self._ducked = True
        self._apply()

    def restore(self) -> None:
        self._ducked = False
        self._apply()

    def stop(self) -> None:
        if self._backend is not None:
            self._backend.stop()

    def _volume(self) -> float:
        return Config.MUSIC_VOLUME * (Config.MUSIC_DUCK_FACTOR if self._ducked else 1.0)

    def _apply(self) -> None:
        if self._backend is not None and not self._fading:
            self._backend.set_volume(self._volume())
