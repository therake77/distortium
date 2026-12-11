from __future__ import annotations

import random
from typing import ClassVar

import pygame
from pygame.mixer import Channel, Sound

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_tuning import SoundTuning
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class SoundLibrary:
    '''Los efectos de sonido, uno por ``SoundCue``, cargados de archivos (patrones Flyweight y Facade).

    Cada efecto se carga una sola vez (``AssetManager.load_sound``) y se comparte: todos los que suenan
    piden por el significado (``play(SoundCue.HURT)``) sin saber de rutas, mezcladores ni volúmenes. Si el
    audio está apagado, no hay salida de sonido o falta el archivo, ``play`` no hace nada y devuelve
    ``False``: quien lo llama nunca tiene que preguntar.

    Hay una instancia compartida (``shared``), como ``ToneSynth``: el juego tiene un solo mezclador. Las
    pruebas pueden armar una propia con otro ``AssetManager``.

    Variantes: junto al archivo de un efecto pueden estar ``<nombre>_2``, ``<nombre>_3``... (la misma
    extensión). Si existen, ``play`` elige una al azar cada vez; sin ellas, siempre suena el mismo.
    '''

    DIR : ClassVar[str] = "sounds/"
    FILES : ClassVar[dict[SoundCue, str]] = {SoundCue.PARRY: Config.PARRY_SOUND}       # el resto: sounds/<cue>.wav
    MAX_VARIANTS : ClassVar[int] = 9

    _shared : ClassVar[SoundLibrary | None] = None

    assets : AssetManager
    volume : float
    _ready : set[str]
    _variants : dict[SoundCue, tuple[str, ...]]
    _loops : list[Channel]

    def __init__(self, assets : AssetManager, volume : float = Config.SFX_VOLUME) -> None:
        self.assets = assets
        self.volume = volume
        self._ready = set()
        self._variants = {}
        self._loops = []

    @classmethod
    def shared(cls) -> SoundLibrary:
        '''La biblioteca del juego, sobre la carpeta de assets de ``Config`` (se arma la primera vez).'''
        if cls._shared is None:
            cls._shared = cls(AssetManager(Config.ASSETS_DIR))
        return cls._shared

    @classmethod
    def path(cls, cue : SoundCue) -> str:
        '''El archivo del efecto, relativo a la carpeta de assets.'''
        if cue in cls.FILES:
            return cls.FILES[cue]
        if cue in SoundTuning.EFFECTS:
            return f"{SoundTuning.EFFECTS_DIR}{cue.value}.ogg"
        return f"{cls.DIR}{cue.value}.wav"

    def paths(self, cue : SoundCue) -> tuple[str, ...]:
        '''El archivo del efecto y sus variantes ``_2``, ``_3``... que existan en disco.'''
        if cue not in self._variants:
            main = self.path(cue)
            stem, _, extension = main.rpartition(".")
            found = [main]
            for number in range(2, self.MAX_VARIANTS + 1):
                candidate = f"{stem}_{number}.{extension}"
                if not (self.assets.root / candidate).is_file():
                    break
                found.append(candidate)
            self._variants[cue] = tuple(found)
        return self._variants[cue]

    def sound(self, cue : SoundCue) -> Sound | None:
        '''Una de las variantes cargadas (con su volumen), o ``None`` si no puede sonar.'''
        return self._load(random.choice(self.paths(cue)), cue)

    def _load(self, path : str, cue : SoundCue) -> Sound | None:
        sound = self.assets.load_sound(path)
        if sound is not None and path not in self._ready:
            sound.set_volume(SoundTuning.VOLUMES.get(cue, self.volume))
            self._ready.add(path)
        return sound

    def preload(self, *cues : SoundCue) -> None:
        '''Carga de antemano (sin argumentos, todos), para que leer un archivo no frene un golpe.'''
        for cue in cues or tuple(SoundCue):
            for path in self.paths(cue):
                self._load(path, cue)

    def play(self, cue : SoundCue) -> bool:
        '''Suena ``cue``. Devuelve si sonó.'''
        sound = self.sound(cue)
        if sound is None:
            return False
        sound.play()
        return True

    def loop(self, cue : SoundCue) -> Channel | None:
        '''Suena ``cue`` en bucle y devuelve su canal para frenarlo (``channel.stop()``), o ``None`` si no suena.'''
        sound = self.sound(cue)
        channel = sound.play(loops=-1) if sound is not None else None
        if channel is not None:
            self._loops.append(channel)
        return channel

    def release(self, channel : Channel) -> None:
        '''Corta un bucle y lo olvida (el canal vuelve al mezclador y puede reutilizarse).'''
        channel.stop()
        if channel in self._loops:
            self._loops.remove(channel)

    def stop_loops(self) -> None:
        '''Corta todos los bucles en curso (al dejar un nivel: ningún bucle sigue sonando en un menú).'''
        for channel in self._loops:
            channel.stop()
        self._loops.clear()

    @staticmethod
    def pause_all() -> None:
        '''Congela los efectos que suenan (la pausa); la música, que es otro flujo, la maneja ``MusicPlayer``.'''
        if pygame.mixer.get_init() is not None:
            pygame.mixer.pause()

    @staticmethod
    def resume_all() -> None:
        if pygame.mixer.get_init() is not None:
            pygame.mixer.unpause()
