from __future__ import annotations

from typing import ClassVar

from pygame.mixer import Sound

from distortium.audio.sound_cue import SoundCue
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
    '''

    DIR : ClassVar[str] = "sounds/"
    FILES : ClassVar[dict[SoundCue, str]] = {SoundCue.PARRY: Config.PARRY_SOUND}       # el resto: sounds/<cue>.wav
    VOLUMES : ClassVar[dict[SoundCue, float]] = {SoundCue.PARRY: Config.PARRY_SOUND_VOLUME}

    _shared : ClassVar[SoundLibrary | None] = None

    assets : AssetManager
    volume : float              # volumen general de los efectos (cada uno puede tener el suyo en ``VOLUMES``)
    _ready : set[SoundCue]      # efectos a los que ya se les puso el volumen

    def __init__(self, assets : AssetManager, volume : float = Config.SFX_VOLUME) -> None:
        self.assets = assets
        self.volume = volume
        self._ready = set()

    @classmethod
    def shared(cls) -> SoundLibrary:
        '''La biblioteca del juego, sobre la carpeta de assets de ``Config`` (se arma la primera vez).'''
        if cls._shared is None:
            cls._shared = cls(AssetManager(Config.ASSETS_DIR))
        return cls._shared

    @classmethod
    def path(cls, cue : SoundCue) -> str:
        '''El archivo del efecto, relativo a la carpeta de assets.'''
        return cls.FILES.get(cue, f"{cls.DIR}{cue.value}.wav")

    def sound(self, cue : SoundCue) -> Sound | None:
        '''El sonido cargado (con su volumen), o ``None`` si no puede sonar.'''
        sound = self.assets.load_sound(self.path(cue))
        if sound is not None and cue not in self._ready:
            sound.set_volume(self.VOLUMES.get(cue, self.volume))
            self._ready.add(cue)
        return sound

    def preload(self, *cues : SoundCue) -> None:
        '''Carga de antemano (sin argumentos, todos), para que leer un archivo no frene un golpe.'''
        for cue in cues or tuple(SoundCue):
            self.sound(cue)

    def play(self, cue : SoundCue) -> bool:
        '''Suena ``cue``. Devuelve si sonó.'''
        sound = self.sound(cue)
        if sound is None:
            return False
        sound.play()
        return True
