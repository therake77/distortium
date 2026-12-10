from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

from pygame import Rect

from distortium.render.renderer import Color
from distortium.vfx.particles.particle_kind import ParticleKind
from distortium.vfx.particles.particle_pool import ParticlePool


class Motion(ABC):
    '''Estrategia de movimiento y de zona de aparición de una partícula (patrón Strategy).'''

    @abstractmethod
    def velocity(self, rng : random.Random, index : int, count : int) -> tuple[float, float]:
        '''Velocidad inicial en px/s de la partícula ``index`` de una tanda de ``count``.'''

    @abstractmethod
    def region(self, view : Rect, band : int) -> Rect:
        '''Dónde aparecen las partículas nuevas dentro de la vista ``view``.'''


@dataclass(frozen=True)
class Falling(Motion):
    '''Cae desde arriba con un vaivén lateral de hasta ``sway`` px/s.'''
    speed : tuple[float, float]
    sway : float

    def velocity(self, rng : random.Random, index : int, count : int) -> tuple[float, float]:
        return rng.uniform(-self.sway, self.sway), rng.uniform(*self.speed)

    def region(self, view : Rect, band : int) -> Rect:
        return Rect(view.left, view.top - band, view.width, band)


@dataclass(frozen=True)
class Rising(Motion):
    '''Sube desde abajo con un vaivén lateral de hasta ``sway`` px/s.'''
    speed : tuple[float, float]
    sway : float

    def velocity(self, rng : random.Random, index : int, count : int) -> tuple[float, float]:
        return rng.uniform(-self.sway, self.sway), -rng.uniform(*self.speed)

    def region(self, view : Rect, band : int) -> Rect:
        return Rect(view.left, view.bottom, view.width, band)


@dataclass(frozen=True)
class Drifting(Motion):
    '''Deriva en cualquier dirección, con una leve subida de ``lift`` px/s.'''
    speed : tuple[float, float]
    lift : float

    def velocity(self, rng : random.Random, index : int, count : int) -> tuple[float, float]:
        angle = rng.uniform(0.0, math.tau)
        speed = rng.uniform(*self.speed)
        return math.cos(angle) * speed, math.sin(angle) * speed - self.lift

    def region(self, view : Rect, band : int) -> Rect:
        return view


@dataclass(frozen=True)
class Burst(Motion):
    '''Sale en abanico radial desde un punto, repartido parejo entre las partículas de la tanda.'''
    speed : tuple[float, float]

    def velocity(self, rng : random.Random, index : int, count : int) -> tuple[float, float]:
        angle = math.tau * (index + rng.random() * 0.5) / max(1, count)
        speed = rng.uniform(*self.speed)
        return math.cos(angle) * speed, math.sin(angle) * speed

    def region(self, view : Rect, band : int) -> Rect:
        return view


@dataclass(frozen=True)
class EmitterSpec:
    '''Qué emite un emisor: tipo, movimiento, vida (s), tinte, opacidad máxima y frenado.'''
    kind : ParticleKind
    motion : Motion
    life : tuple[float, float]
    tint : Color
    peak : int = 255
    damping : float = 0.0


class ParticleEmitter:
    '''Lanza partículas de un ``EmitterSpec`` en un ``ParticlePool``.'''

    spec : EmitterSpec
    _rng : random.Random

    def __init__(self, spec : EmitterSpec, rng : random.Random) -> None:
        self.spec = spec
        self._rng = rng

    def emit(self, pool : ParticlePool, region : Rect, count : int, *, tint : Color | None = None, prefill : bool = False) -> int:
        '''Lanza ``count`` partículas repartidas al azar en ``region``. Con ``prefill`` nacen ya con edad al azar.'''
        spec, rng = self.spec, self._rng
        spawned = 0
        for index in range(count):
            vx, vy = spec.motion.velocity(rng, index, count)
            life = rng.uniform(*spec.life)
            age = rng.uniform(0.0, life * 0.9) if prefill else 0.0
            x = region.left + rng.random() * region.width
            y = region.top + rng.random() * region.height
            if prefill:
                x, y = x + vx * age, y + vy * age
            if pool.spawn(spec.kind, x, y, vx, vy, life, rng.randrange(len(spec.kind.sizes)), tint or spec.tint,
                          damping=spec.damping, peak=spec.peak, age=age):
                spawned += 1
        return spawned
