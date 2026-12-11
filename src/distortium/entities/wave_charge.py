from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.entities.base import Entity
from distortium.entities.effects import FlareEffect, MistEffect, RingEffect
from distortium.entities.resonance import Resonance
from distortium.entities.sound_wave import SoundWave, WaveTier
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World

# Dónde está el diapasón en la mano: (pomo, púas) en el mundo, o ``None`` si no se sabe
ForkLocator = Callable[[], tuple[Vector2, Vector2] | None]


class ChargePhase(StrEnum):
    IDLE = "idle"
    CHARGING = "charging"      # levanta el diapasón vertical; las púas vibran y la carga sube
    RELEASING = "releasing"    # clava el pomo en el suelo: a los ``WAVE_STAMP_TIME`` s sale la onda


@dataclass(frozen=True)
class WaveFired:
    '''Lo que ``WaveCharge`` avisa cuando sale una onda: con qué tramo, desde dónde y si era la afinada.'''

    tier : WaveTier
    point : Vector2
    tuned : bool


class WaveCharge:
    '''La onda sonora cargada del diapasón: mantener atacar carga, soltar clava el pomo y sale la onda.

    - Apretar atacar sigue dando el primer golpe del combo al instante. Si se mantiene ``WAVE_HOLD_START``
      s, apenas el arma queda libre empieza a cargar (levanta el diapasón con las dos manos).
    - Tramos de carga: menos de ``WAVE_MIN_CHARGE`` s, soltar cancela; hasta ``WAVE_FULL_CHARGE`` s, onda
      corta; después, onda completa. Cada tramo alcanzado destella en las púas.
    - Si el diapasón está afinado (``Resonance.tuned``, un combo entero que acertó) la carga empieza
      llena y la onda sale amplificada (la "afinada") al soltar; eso gasta la afinación.
    - Al soltar, el profesor clava el pomo contra el suelo (``RELEASING``) y la onda nace de ese punto
      hacia ``aim``, abierta en un cono de ``WAVE_CONE`` grados. En el suelo, el cono no se mete en el
      piso: su borde de abajo queda a ras del suelo.

    No sabe de teclas: ``PlayerController`` le dice en cada paso si atacar sigue apretado, si se puede
    empezar a cargar y hacia dónde se apunta. ``fork`` (lo da el ``Player``) ubica el diapasón para los
    efectos y para el punto de impacto. Mientras dura, ``AimGuide`` muestra hacia dónde saldrá la onda.

    Cada onda que sale se avisa a los suscriptores (``subscribe``, patrón Observer) con un ``WaveFired``:
    el sonido y las partículas se enganchan ahí.
    '''

    RING_EVERY : float = 0.14       # s entre anillos que se cierran hacia las púas mientras carga
    RING : Color = (236, 230, 222, 200)
    FLARE : tuple[Color, Color] = ((236, 230, 222), (255, 244, 228))   # destello al llegar a cada tramo
    TUNED_PULSE : float = 0.45      # s entre destellos en las púas mientras el diapasón está afinado
    TUNED_COLOR : Color = (255, 214, 200)

    resonance : Resonance
    fork : ForkLocator
    tip : Callable[[], Vector2]     # las púas del diapasón que se vea (en la mano o a la espalda)
    accent : Color
    tiers : tuple[WaveTier, WaveTier, WaveTier]
    phase : ChargePhase
    hold : float                    # s que lleva apretado atacar (antes de cargar)
    charge : float                  # s de carga
    reached : int                   # tramo ya anunciado (-1 ninguno)
    tier : WaveTier | None          # el tramo con que se soltó
    release : Timer
    fired : bool
    waves_fired : int               # ondas soltadas desde que se creó (estadísticas del modo desafío)
    aim : Vector2
    grounded : bool
    floor_y : float                 # la base del jugador: ahí golpea el pomo si está parado
    ring_timer : Timer
    pulse_timer : Timer
    guide : AimGuide | None
    listeners : list[Callable[[WaveFired], None]]

    def __init__(self, resonance : Resonance, accent : Color) -> None:
        self.resonance = resonance
        self.fork = lambda: None
        self.tip = lambda: Vector2(0, 0)
        self.accent = accent
        self.tiers = WaveTier.all()
        self.phase = ChargePhase.IDLE
        self.hold = 0.0
        self.charge = 0.0
        self.reached = -1
        self.tier = None
        self.release = Timer(Config.WAVE_RELEASE_TIME)
        self.fired = False
        self.waves_fired = 0
        self.aim = Vector2(1, 0)
        self.grounded = True
        self.floor_y = 0.0
        self.ring_timer = Timer(self.RING_EVERY)
        self.pulse_timer = Timer(self.TUNED_PULSE)
        self.guide = None
        self.listeners = []

    def subscribe(self, listener : Callable[[WaveFired], None]) -> None:
        self.listeners.append(listener)

    # ------------------------------------------------------------------ consultas

    @property
    def busy(self) -> bool:
        return self.phase != ChargePhase.IDLE

    @property
    def charging(self) -> bool:
        return self.phase == ChargePhase.CHARGING

    @property
    def move_factor(self) -> float:
        if self.phase == ChargePhase.CHARGING:
            return Config.WAVE_MOVE_FACTOR
        return 0.0 if self.phase == ChargePhase.RELEASING else 1.0

    @property
    def tuned(self) -> bool:
        return self.resonance.tuned

    def level(self) -> int:
        '''Tramo que saldría si soltara ahora: -1 nada, 0 corta, 1 completa, 2 afinada.'''
        if self.tuned:
            return 2
        if self.charge >= Config.WAVE_FULL_CHARGE:
            return 1
        return 0 if self.charge >= Config.WAVE_MIN_CHARGE else -1

    # ------------------------------------------------------------------ paso

    def update(
            self,
            dt : float,
            world : World,
            held : bool,
            can_start : bool,
            aim : Vector2,
            grounded : bool,
            floor_y : float
        ) -> None:
        self.grounded = grounded
        self.floor_y = floor_y
        if held and self.phase != ChargePhase.RELEASING:
            self.aim = self._flatten(aim, grounded)     # al soltar queda la última dirección
        self._tuned_glow(dt, world)
        if self.phase == ChargePhase.IDLE:
            self.hold = self.hold + dt if held else 0.0
            if held and self.hold >= Config.WAVE_HOLD_START and can_start:
                self._begin(world)
        elif self.phase == ChargePhase.CHARGING:
            if not held:
                self._let_go()
            else:
                self.charge += dt
                self._charging_effects(dt, world)
        elif self.phase == ChargePhase.RELEASING:
            self.release.update(dt)
            if not self.fired and Config.WAVE_RELEASE_TIME - self.release.remaining >= Config.WAVE_STAMP_TIME:
                self._fire(world)
            if not self.release.active:
                self.phase = ChargePhase.IDLE
                self.hold = 0.0

    def cancel(self) -> None:
        '''Lo interrumpe un golpe o un empujón (la carga se pierde; la afinación no).'''
        self.phase = ChargePhase.IDLE
        self.hold = 0.0
        self.charge = 0.0
        self.release.stop()
        self._drop_guide()

    # ------------------------------------------------------------------ fases

    def _begin(self, world : World) -> None:
        self.phase = ChargePhase.CHARGING
        self.charge = 0.0
        self.reached = -1
        self.ring_timer.stop()
        self.guide = AimGuide(world.vfx, self)
        world.add(self.guide)

    def _let_go(self) -> None:
        level = self.level()
        self._drop_guide()
        if level < 0:
            self.phase = ChargePhase.IDLE
            self.hold = 0.0
            return
        self.tier = self.tiers[level]
        if level == 2:
            self.resonance.consume()
        self.phase = ChargePhase.RELEASING
        self.release.start()
        self.fired = False

    def _fire(self, world : World) -> None:
        '''El pomo toca el suelo: anillos y polvo en el punto, temblor, y la onda sale de ahí.'''
        self.fired = True
        self.waves_fired += 1
        assert self.tier is not None
        point = self.stamp_point()
        world.add(SoundWave(world.vfx, point, self.aim, self.tier, self.accent,
                            floor_y=self.floor_y if self.grounded else None))
        fired = WaveFired(self.tier, Vector2(point), self.tier is self.tiers[-1])
        for listener in list(self.listeners):
            listener(fired)
        strong = self.tier.name != "corta"
        world.add(RingEffect(world.vfx, point, 4, 30 if strong else 20, 0.28, self.RING, width=2, frames=6))
        if self.grounded:
            for side in (-1, 1):
                world.add(MistEffect(world.vfx, point + Vector2(side * 6, -2), 6, 22, 0.4, (210, 204, 198, 160),
                                     velocity=Vector2(side * 50, -12), squash=0.45))
        world.shake(0.22 if strong else 0.12)

    def stamp_point(self) -> Vector2:
        '''Dónde golpea el pomo: el extremo bajo del diapasón (apoyado en el suelo si está parado).'''
        ends = self.fork()
        point = Vector2(ends[0]) if ends is not None else Vector2(self.tip())
        if self.grounded:
            point.y = self.floor_y - 2
        return point


    # ------------------------------------------------------------------ efectos

    def _charging_effects(self, dt : float, world : World) -> None:
        '''Anillos que se cierran hacia las púas (la energía entra al diapasón) y un destello por tramo.'''
        self.ring_timer.update(dt)
        tip = self._tines()
        if not self.ring_timer.active:
            self.ring_timer.start()
            radius = 34 if self.level() >= 1 else 24
            world.add(RingEffect(world.vfx, tip, radius, 4, 0.2, self.RING, width=2, frames=6))
        level = self.level()
        if level > self.reached:
            self.reached = level
            if level >= 0:
                color = self.FLARE[min(level, 1)] if level < 2 else self.TUNED_COLOR
                world.add(FlareEffect(world.vfx, self._tines, 26.0 + 14.0 * level, 0.28, color))
                if level >= 1:
                    world.shake(0.06)

    def _tuned_glow(self, dt : float, world : World) -> None:
        '''Mientras el diapasón está afinado, las púas laten con un destello tenue.'''
        if not self.tuned:
            self.pulse_timer.stop()
            return
        self.pulse_timer.update(dt)
        if not self.pulse_timer.active:
            self.pulse_timer.start()
            world.add(FlareEffect(world.vfx, self.tip, 22.0, 0.32, self.TUNED_COLOR))

    def _tines(self) -> Vector2:
        ends = self.fork()
        return Vector2(ends[1]) if ends is not None else Vector2(self.tip())

    def _drop_guide(self) -> None:
        if self.guide is not None:
            self.guide.kill()
            self.guide = None

    @staticmethod
    def _flatten(aim : Vector2, grounded : bool) -> Vector2:
        '''En el suelo, el cono no puede meterse en el piso: su borde de abajo queda, como mucho, a ras del
        suelo (la dirección sube al menos media abertura del cono).'''
        if aim.length_squared() < 1e-6:
            aim = Vector2(1, 0)
        if not grounded:
            return aim.normalize()
        side = math.copysign(1.0, aim.x)
        elevation = math.degrees(math.atan2(-aim.y, abs(aim.x)))
        elevation = max(Config.WAVE_CONE / 2, elevation)
        rad = math.radians(elevation)
        return Vector2(side * math.cos(rad), -math.sin(rad))


class AimGuide(Entity):
    '''Hacia dónde saldrá la onda mientras se carga: dos arcos tenues del cono, cerca del punto de impacto
    y abiertos hacia ``charge.aim``. Se avivan al llegar a cada tramo.'''

    DRAW_LAYER : int = 38
    COLOR : Color = (236, 230, 222)
    RADII : tuple[float, float] = (26.0, 40.0)

    charge : WaveCharge
    vfx : VfxLibrary

    def __init__(self, vfx : VfxLibrary, charge : WaveCharge) -> None:
        super().__init__(Vector2(0, 0))
        self.vfx = vfx
        self.charge = charge

    @override
    def update(self, dt : float, world : World) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        level = self.charge.level()
        strength = (0.25, 0.42, 0.6, 0.7)[level + 1]
        center = self.charge.stamp_point() - camera_offset
        heading = math.atan2(self.charge.aim.y, self.charge.aim.x)
        half = math.radians(Config.WAVE_CONE / 2)
        floor = self.charge.floor_y - camera_offset.y if self.charge.grounded else None
        for index, radius in enumerate(self.RADII):
            SoundWave.draw_arc(renderer, self.vfx, center, heading, half, radius, strength * (1 - 0.35 * index),
                               self.COLOR, 0, floor)
