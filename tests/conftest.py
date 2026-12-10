'''Configuración común de las pruebas: sin ventana ni placa de sonido reales.

SDL usa los controladores "dummy" (hay que fijarlos antes de iniciar pygame). Las pruebas que cargan
imágenes piden ``display``: ``AssetManager`` las convierte con ``convert_alpha``, que necesita una ventana.
'''
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402

from distortium.audio.sound_cue import SoundCue  # noqa: E402
from distortium.shared.asset_manager import AssetManager  # noqa: E402
from distortium.shared.config import Config  # noqa: E402


@pytest.fixture
def display():
    '''pygame iniciado con una ventana mínima (sin pantalla real).'''
    pygame.init()
    pygame.display.set_mode((64, 64))
    yield
    pygame.quit()


@pytest.fixture
def assets(display) -> AssetManager:
    return AssetManager(Config.ASSETS_DIR)


class RecordingSounds:
    '''Una ``SoundLibrary`` falsa: anota qué efectos se pidieron, en orden.'''

    def __init__(self) -> None:
        self.played : list[SoundCue] = []

    def play(self, cue : SoundCue) -> bool:
        self.played.append(cue)
        return True

    def preload(self, *cues : SoundCue) -> None:
        pass


@pytest.fixture
def sounds() -> RecordingSounds:
    return RecordingSounds()
