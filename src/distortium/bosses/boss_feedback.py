from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.vfx.impact import EffectFactory, ImpactPreset

if TYPE_CHECKING:
    from distortium.bosses.rigged_creature import RiggedCreature


class BossFeedback:
    '''Base de los observadores de feedback de los jefes (patrón Observer + Template Method).

    Cada jefe avisa con sus eventos (``TigerEvent``, ``ChestEvent``, ``FrogEvent``); la subclase dice qué
    ``ImpactPreset`` le toca a cada uno (``PRESETS``), qué efectos de imagen más se suman (``EXTRAS``, por
    ejemplo la grieta junto a la onda del suelo) y dónde ocurre (``point``). Aquí solo se pide
    ``World.impact``: el sonido lo ponen los ``*Audio`` y el jefe no sabe de ninguno de los dos.
    '''

    PRESETS : Mapping[StrEnum, ImpactPreset] = {}
    EXTRAS : Mapping[StrEnum, tuple[EffectFactory, ...]] = {}

    boss : RiggedCreature

    def _on_event(self, event : StrEnum) -> None:
        preset = self.PRESETS.get(event)
        world = self.boss.world
        if preset is None or world is None:
            return
        point, facing = self.point(event), self.boss.facing
        world.impact(preset, point, facing)
        for factory in self.EXTRAS.get(event, ()):
            effect = factory(world.vfx, Vector2(point), facing)
            if effect is not None:
                world.add(effect)

    def point(self, event : StrEnum) -> Vector2:
        '''Dónde ocurre el impacto de ``event`` (por defecto, el centro del jefe).'''
        return Vector2(self.boss.center)
