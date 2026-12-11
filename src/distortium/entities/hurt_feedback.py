from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.entities.health import Health, HealthEvent
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.vfx.impact_tuning import ImpactTuning

if TYPE_CHECKING:
    from distortium.world.base import World


class HurtFeedback:
    '''Retroalimentación de recibir daño (patrón Observer de la vida del jugador), hermana de ``ParryFeedback``.

    Al recibir daño: congela el mundo ``HURT_FREEZE`` s, hace temblar la cámara (``HURT_SHAKE``), enciende
    el borde rojo de la pantalla ``HURT_FLASH_TIME`` s (``intensity``, lo dibuja el HUD) y pide
    ``ImpactTuning.PLAYER_HURT`` en el punto del golpe: el borde del profesor del lado de donde vino
    (``struck``, que le avisa el ``Player`` con el ``Attack``). El sonido es de ``CombatAudio``.

    El aviso llega cuando el golpe se resuelve (durante el ``update`` del atacante) y el congelado sale en
    el siguiente ``update``, que trae el mundo, igual que ``ParryFeedback``.
    '''

    SURFACE : float = 14.0

    flash : Timer
    pending : int               # golpes recibidos desde el último ``update``
    center : Callable[[], Vector2]
    blow : tuple[Vector2, int] | None

    def __init__(self, health : Health, center : Callable[[], Vector2] | None = None) -> None:
        self.flash = Timer(Config.HURT_FLASH_TIME)
        self.pending = 0
        self.center = center if center is not None else lambda: Vector2()
        self.blow = None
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
            if self.blow is not None:
                point, facing = self.blow
                world.impact(ImpactTuning.PLAYER_HURT, point, facing)
                self.blow = None

    def struck(self, origin : Vector2 | None) -> None:
        '''El golpe que acaba de dañar vino de ``origin`` (``None``: de ningún lado en particular).'''
        center = Vector2(self.center())
        away = Vector2(origin) - center if origin is not None else Vector2()
        if away.length_squared() < 1:
            self.blow = (center, 1)
            return
        self.blow = (center + away.normalize() * self.SURFACE, -1 if away.x > 0 else 1)

    def reset(self) -> None:
        self.flash.stop()
        self.pending = 0
        self.blow = None

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.flash.start()
            self.pending += 1
