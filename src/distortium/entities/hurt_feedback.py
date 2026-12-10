from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.entities.health import Health, HealthEvent
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.world.base import World


class HurtFeedback:
    '''Observador de la vida del jugador: al recibir daño, hit-stop, temblor, sonido y viñeta roja.'''

    FREEZE_TIME : float = 0.06
    SHAKE_AMOUNT : float = 0.3
    FLASH_TIME : float = 0.25

    flash : Timer
    world : World | None

    def __init__(self, health : Health) -> None:
        self.flash = Timer(self.FLASH_TIME)
        self.world = None
        health.subscribe(self._on_health)

    @property
    def intensity(self) -> float:
        '''Cuánto se ve la viñeta roja, de 0 a 1.'''
        return self.flash.remaining / self.FLASH_TIME

    def bind(self, world : World) -> None:
        self.world = world

    def update(self, dt : float) -> None:
        self.flash.update(dt)

    def reset(self) -> None:
        self.flash.stop()

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event != HealthEvent.DAMAGED:
            return
        self.flash.start()
        SoundBank.shared().play(SoundCue.HURT)
        if self.world is not None:
            self.world.freeze(self.FREEZE_TIME)
            self.world.shake(self.SHAKE_AMOUNT)
