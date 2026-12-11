from __future__ import annotations

from typing import override

from distortium.entities.base import Entity
from distortium.world.base import World, WorldSystem


class FallZone(WorldSystem):
    '''El vacío de un nivel: si el cuerpo de ``target`` baja de ``kill_y`` (la hitbox entera por debajo de
    esa línea), muere una sola vez.

    Es un ``WorldSystem`` genérico: no sabe de jefes ni de plataformas, solo de una línea. La muerte
    sigue el camino normal (``Health.kill`` avisa ``DIED``; el jugador cede a la niebla y el nivel emite
    ``PlayerDied`` por ``LevelEvents.watch_player``), así que la escena de juego reintenta o termina el
    desafío igual que con cualquier otra muerte. ``triggered`` queda en ``True`` desde la caída.

    ``disarm`` apaga el vacío (la pelea terminó y ya no hay nada que perder).
    '''

    target : Entity
    kill_y : float
    triggered : bool
    armed : bool

    def __init__(self, target : Entity, kill_y : float) -> None:
        self.target = target
        self.kill_y = kill_y
        self.triggered = False
        self.armed = True

    def disarm(self) -> None:
        self.armed = False

    @override
    def update(self, dt : float, world : World) -> None:
        if self.triggered or not self.armed or not self.target.alive:
            return
        health = self.target.health
        if health is None or not health.alive:
            return
        if self.target.rect.top > self.kill_y:
            self.triggered = True
            health.kill()
