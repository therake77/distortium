from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.render.renderer import Color
from distortium.vfx.particles.particle_tuning import BurstSpec

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.vfx.vfx_library import VfxLibrary

EffectFactory = Callable[["VfxLibrary", Vector2, int], "Entity | None"]


@dataclass(frozen=True)
class ImpactPreset:
    '''Todo el feedback no sonoro de un golpe, junto (patrón Facade sobre el mundo y la cámara).

    ``shake``: trauma de la cámara (0..1). ``quake``: s de temblor vertical sostenido. ``freeze``: s de
    hit-stop. ``zoom_punch``: golpe de zoom (positivo acerca, negativo aleja). ``burst``: ráfaga de
    partículas (con ``tint`` opcional). ``effect``: fábrica de la entidad de efecto (``vfx, punto, mira`` ->
    ``Entity`` o ``None`` si falta su textura). No lleva sonido: ese lo ponen los observadores ``*Audio``.
    ``World.impact`` lo aplica entero.
    '''
    shake : float = 0.0
    quake : float = 0.0
    freeze : float = 0.0
    zoom_punch : float = 0.0
    burst : BurstSpec | None = None
    tint : Color | None = None
    effect : EffectFactory | None = None
