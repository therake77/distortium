from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Vector2
from pygame.mixer import Sound

from distortium.entities.base import Entity
from distortium.entities.effects import FlareEffect, RingEffect
from distortium.entities.parry import Parry, ParryEvent
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World

# Dónde está el diapasón en la mano: (pomo, púas) en el mundo, o ``None`` si no se sabe
SpearLocator = Callable[[], tuple[Vector2, Vector2] | None]


class ShaftGlow(Entity):
    '''Un brillo que recorre el asta del diapasón (``assets/vfx/asta_brillo.png``), del pomo a las púas.

    Sigue al diapasón (``spear`` se pide a cada paso) y se apaga en ``lifetime`` s. ``strength`` (0..1)
    es su intensidad máxima: tenue al levantar la guardia, plena al rebatir. Suma luz (``ADD``).
    '''

    DRAW_LAYER : int = 36
    ALPHA_STEP : int = 15
    COLOR : Color = (255, 246, 230)

    vfx : VfxLibrary
    spear : SpearLocator
    lifetime : float
    strength : float
    time : float

    def __init__(self, vfx : VfxLibrary, spear : SpearLocator, lifetime : float, strength : float) -> None:
        super().__init__(Vector2(0, 0))
        self.vfx = vfx
        self.spear = spear
        self.lifetime = lifetime
        self.strength = strength
        self.time = 0.0

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        ends = self.spear()
        if ends is None:
            return
        pommel, tines = ends
        along = tines - pommel
        if along.length_squared() < 1:
            return
        image = self.vfx.shaft_glow(along.length())
        k = min(self.time / self.lifetime, 1.0)
        alpha = round(255 * self.strength * (1 - k) ** 1.5 / self.ALPHA_STEP) * self.ALPHA_STEP
        if alpha <= 0:
            return
        angle = round(-math.degrees(math.atan2(along.y, along.x)) / 2) * 2
        corner = (pommel + tines) / 2 - camera_offset - Vector2(image.get_size()) / 2
        renderer.draw(image, Vector2(round(corner.x), round(corner.y)), angle=angle, alpha=alpha,
                      blend=BlendMode.ADD, tint=self.COLOR)


class ParryFeedback:
    '''Lo que se ve al rebatir con el diapasón cruzado (``Parry`` no sabe de esto: se engancha a sus eventos).

    - ``STARTED``: un brillo tenue recorre el asta al levantar la guardia.
    - ``SUCCEEDED``: suena ``sound`` (``Config.PARRY_SOUND``) en el acto; el asta se ilumina entera, como
      un diapasón golpeado; en las púas estalla un destello en estrella con anillos blancos y del color
      de acento del piso; el mundo se congela un instante (``FREEZE``, el peso del impacto), pasa a
      cámara lenta (``SLOW``) y la cámara tiembla. Así rebatir se siente distinto de acertar un golpe.
    - ``WHIFFED``: un anillo gris y opaco en las púas (el mismo "sonido falso" de un golpe que no daña).

    Los eventos llegan cuando ocurren (a veces durante el ``update`` de un enemigo) y se resuelven en el
    siguiente ``update``, que trae el mundo donde sumar los efectos.
    '''

    GUARD_GLOW : tuple[float, float] = (0.14, 0.45)     # (s, intensidad) al levantar la guardia
    PARRY_GLOW : tuple[float, float] = (0.30, 1.0)      # al rebatir
    FLARE_SIZE : float = 60.0
    FLARE_TIME : float = 0.34
    FLARE_COLOR : Color = (255, 238, 210)
    RING : Color = (240, 236, 228, 235)
    DULL : Color = (170, 166, 160, 160)
    FREEZE : float = 0.06                               # s congelado al rebatir (un golpe acierta 0.05)
    SLOW : tuple[float, float] = (0.2, 0.28)            # (s, fracción de velocidad) de la cámara lenta
    SHAKE : float = 0.4

    spear : SpearLocator
    fallback : Callable[[], Vector2]            # dónde poner los destellos si no se sabe dónde está el diapasón
    accent : Color
    sound : Sound | None                        # el golpe del parry (``None``: en silencio)
    pending : list[ParryEvent]

    def __init__(
            self,
            parry : Parry,
            spear : SpearLocator,
            fallback : Callable[[], Vector2],
            accent : Color,
            sound : Sound | None = None
        ) -> None:
        self.spear = spear
        self.fallback = fallback
        self.accent = accent
        self.sound = sound
        if sound is not None:
            sound.set_volume(Config.PARRY_SOUND_VOLUME)
        self.pending = []
        parry.subscribe(self._on_event)

    def _on_event(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED and self.sound is not None:
            self.sound.play()           # el sonido no espera al siguiente update: suena con el impacto
        self.pending.append(event)

    def reset(self) -> None:
        self.pending.clear()

    def update(self, world : World) -> None:
        events, self.pending = self.pending, []
        for event in events:
            if event == ParryEvent.STARTED:
                world.add(ShaftGlow(world.vfx, self.spear, *self.GUARD_GLOW))
            elif event == ParryEvent.SUCCEEDED:
                self._succeeded(world)
            elif event == ParryEvent.WHIFFED:
                world.add(RingEffect(world.vfx, self._tines(), 3, 14, 0.22, self.DULL, width=2, frames=5))

    def _succeeded(self, world : World) -> None:
        world.add(ShaftGlow(world.vfx, self.spear, *self.PARRY_GLOW))
        world.add(FlareEffect(world.vfx, self._tines, self.FLARE_SIZE, self.FLARE_TIME, self.FLARE_COLOR))
        point = self._tines()
        world.add(RingEffect(world.vfx, point, 6, 46, 0.32, self.RING, width=3, frames=8))
        world.add(RingEffect(world.vfx, point, 4, 28, 0.26, self.accent, width=3, frames=6))
        world.freeze(self.FREEZE)
        world.slow(*self.SLOW)
        world.shake(self.SHAKE)

    def _tines(self) -> Vector2:
        ends = self.spear()
        return Vector2(ends[1]) if ends is not None else self.fallback()
