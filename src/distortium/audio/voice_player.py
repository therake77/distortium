from __future__ import annotations

from pygame.mixer import Channel

from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class VoicePlayer:
    '''Reproductor de voz narrativa sobre un único canal (patrón Facade sobre ``AssetManager``).

    Garantiza que nunca se solapen dos líneas: al reproducir una nueva, detiene la anterior.
    Si el audio está desactivado o falta el archivo, actúa en silencio sin fallar.
    '''

    assets : AssetManager
    volume : float
    current : str | None
    _channel : Channel | None

    def __init__(self, assets : AssetManager, volume : float = Config.SFX_VOLUME) -> None:
        self.assets = assets
        self.volume = volume
        self.current = None
        self._channel = None

    @property
    def active(self) -> bool:
        '''Indica si el último canal de voz sigue sonando.'''
        return self._channel is not None and self._channel.get_busy()

    def play(self, path : str | None) -> bool:
        '''Detiene la voz en curso y reproduce ``path`` (relativo a ``assets/``), si existe.'''
        self.stop()
        if not Config.AUDIO_ENABLED or not path:
            return False
        sound = self.assets.load_sound(path)
        if sound is None:
            return False
        sound.set_volume(self.volume)
        self.current = path
        self._channel = sound.play()
        return True

    def stop(self) -> None:
        '''Corta de inmediato cualquier voz en reproducción.'''
        if self._channel is not None:
            self._channel.stop()
            self._channel = None
        self.current = None
