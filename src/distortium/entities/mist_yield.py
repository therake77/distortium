from __future__ import annotations

import random
from collections.abc import Callable
from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.entities.effects import MistEffect
from distortium.render.renderer import Color
from distortium.vfx.impact_tuning import ImpactTuning

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


class MistYield:
    '''La muerte del jugador: el profesor "cede a la niebla" (temp/jefes.md, Protagonista).

    Componente del ``Player``: al morir (``start``) se desvanece en ``DURATION`` s mientras suelta
    bocanadas de niebla pálida, y al terminar avisa una sola vez a sus suscriptores. El nivel lo
    traduce en ``PlayerDied`` (``LevelEvents.watch_player``); qué pasa después (reintentar, perder
    una vida) no es asunto suyo. Al empezar pide ``ImpactTuning.PLAYER_DEATH`` (el golpe de zoom y la pausa)
    una sola vez. ``reset`` lo deja como nuevo (al reaparecer).
    '''

    DURATION : float = 1.4
    PUFF_EVERY : float = 0.14
    PUFF_COLOR : Color = (236, 232, 226, 190)
    ALPHA_STEP : int = 15           # opacidad cuantizada: el backend pygame no genera una versión por valor

    elapsed : float | None          # s desde que empezó (None: el jugador está vivo)
    done : bool
    announced : bool
    listeners : list[Callable[[], None]]
    rng : random.Random
    _puff : float

    def __init__(self, rng : random.Random | None = None) -> None:
        self.elapsed = None
        self.done = False
        self.announced = False
        self.listeners = []
        self.rng = rng if rng is not None else random.Random()
        self._puff = 0.0

    @property
    def active(self) -> bool:
        '''Se está desvaneciendo (empezó y todavía no terminó).'''
        return self.elapsed is not None and not self.done

    @property
    def progress(self) -> float:
        '''0 (entero) .. 1 (ya cedió del todo).'''
        if self.elapsed is None:
            return 0.0
        return min(self.elapsed / self.DURATION, 1.0)

    def subscribe(self, listener : Callable[[], None]) -> None:
        self.listeners.append(listener)

    def start(self) -> None:
        if self.elapsed is None:
            self.elapsed = 0.0
            self._puff = 0.0

    def reset(self) -> None:
        self.elapsed = None
        self.done = False
        self.announced = False

    def update(self, dt : float, entity : Entity, world : World) -> None:
        if self.elapsed is None or self.done:
            return
        if not self.announced:
            self.announced = True
            world.impact(ImpactTuning.PLAYER_DEATH, Vector2(entity.center), entity.facing)
        self.elapsed += dt
        k = self.progress
        if entity.visual is not None:
            entity.visual.alpha = round(255 * (1.0 - k) / self.ALPHA_STEP) * self.ALPHA_STEP
        self._puff -= dt
        if self._puff <= 0 and k < 0.85:
            self._puff = self.PUFF_EVERY
            box = entity.rect
            x = box.left + self.rng.uniform(0.1, 0.9) * box.width
            y = box.top + self.rng.uniform(0.2, 0.9) * box.height
            world.add(MistEffect(world.vfx, Vector2(x, y), 6, 22, 1.1, self.PUFF_COLOR,
                                 velocity=Vector2(self.rng.uniform(-12, 12), -38), squash=0.8))
        if k >= 1.0:
            self.done = True
            for listener in list(self.listeners):
                listener()
