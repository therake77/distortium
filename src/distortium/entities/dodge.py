from __future__ import annotations

from distortium.shared.config import Config
from distortium.shared.timer import Timer


class Dodge:
    '''Esquiva: impulso horizontal corto con recarga. En el aire se usa una vez hasta tocar el suelo.

    Solo lleva la cuenta (impulso, recarga, aire); ``PlayerController`` decide cuándo se puede iniciar,
    qué corta al arrancar y da los i-frames a través de ``Health.guard``.
    '''

    duration : Timer
    cooldown : Timer
    direction : int
    air_used : bool

    def __init__(self) -> None:
        self.duration = Timer(Config.DODGE_TIME)
        self.cooldown = Timer(Config.DODGE_COOLDOWN)
        self.direction = 1
        self.air_used = False

    @property
    def active(self) -> bool:
        return self.duration.active

    def ready(self, grounded : bool) -> bool:
        return not self.cooldown.active and not self.duration.active and (grounded or not self.air_used)

    def start(self, direction : int, grounded : bool) -> bool:
        if not self.ready(grounded):
            return False
        self.direction = direction
        self.duration.start()
        self.cooldown.start()
        if not grounded:
            self.air_used = True
        return True

    def update(self, dt : float, grounded : bool) -> None:
        self.duration.update(dt)
        self.cooldown.update(dt)
        if grounded and not self.duration.active:
            self.air_used = False

    def reset(self) -> None:
        self.duration.stop()
        self.cooldown.stop()
        self.air_used = False
