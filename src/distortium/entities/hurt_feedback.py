from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.entities.health import Health, HealthEvent
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.world.base import World


class HurtFeedback:
    '''Retroalimentación de recibir daño (patrón Observer de la vida del jugador), hermana de ``ParryFeedback``.

    Al recibir daño: congela el mundo ``HURT_FREEZE`` s, hace temblar la cámara (``HURT_SHAKE``) y enciende
    el borde rojo de la pantalla ``HURT_FLASH_TIME`` s (``intensity``, lo dibuja el HUD). El sonido es de
    ``CombatAudio``.

    El aviso llega cuando el golpe se resuelve (durante el ``update`` del atacante) y el congelado sale en
    el siguiente ``update``, que trae el mundo, igual que ``ParryFeedback``.
    '''

    flash : Timer
    pending : int               # golpes recibidos desde el último ``update``

    def __init__(self, health : Health) -> None:
        self.flash = Timer(Config.HURT_FLASH_TIME)
        self.pending = 0
        health.subscribe(self._on_health)

    @property
    def intensity(self) -> float:
        '''Cuánto se ve el borde rojo, de 0 a 1.'''
        if self.flash.duration <= 0:
            return 0.0
        return self.flash.remaining / self.flash.duration

    def update(self, dt : float, world : World) -> None:
        self.flash.update(dt)
        if self.pending:
            self.pending = 0
            world.freeze(Config.HURT_FREEZE)
            world.shake(Config.HURT_SHAKE)

    def reset(self) -> None:
        self.flash.stop()
        self.pending = 0

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.flash.start()
            self.pending += 1
