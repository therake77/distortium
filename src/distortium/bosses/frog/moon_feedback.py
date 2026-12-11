from __future__ import annotations

from enum import StrEnum
from typing import ClassVar

from pygame import Vector2

from distortium.bosses.frog.broken_moon_backdrop import BackdropEvent, BrokenMoonBackdrop
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.moon_shard import MoonShard, ShardEvent
from distortium.vfx.impact import ImpactPreset
from distortium.vfx.impact_tuning import ImpactTuning
from distortium.world.base import World


class MoonFeedback:
    '''El feedback de cámara y partículas de la luna rota (patrón Observer), la pareja de ``MoonAudio``: escucha
    a los pedazos (``ShardEvent``) y al fondo (``BackdropEvent``) y le pide al mundo el ``ImpactPreset`` de cada
    uno (``World.impact``).

    - Un pedazo se agrieta: temblorcito y esquirlas pálidas. Se suelta y cae: temblor de cámara y polvo.
    - El reflejo se rompe: temblor fuerte y esquirlas. La luna resplandece: temblor sostenido mientras la luz crece.

    Los números salen de ``ImpactTuning``. Un pedazo ocurre donde está; lo del fondo, en el trono.
    '''

    PRESETS : ClassVar[dict[StrEnum, ImpactPreset]] = {
        ShardEvent.CRACKED: ImpactTuning.MOON_CRACK,
        ShardEvent.FELL: ImpactTuning.MOON_FALL,
        BackdropEvent.SHATTERED: ImpactTuning.MOON_SHATTER,
        BackdropEvent.FLARED: ImpactTuning.MOON_FLARE,
    }

    world : World
    field : MoonField | None

    def __init__(self, world : World) -> None:
        self.world = world
        self.field = None

    def bind(self, field : MoonField, backdrop : BrokenMoonBackdrop | None = None) -> None:
        self.field = field
        field.subscribe(self._on_shard)
        if backdrop is not None:
            backdrop.subscribe(self._on_event)

    def _on_shard(self, event : ShardEvent, shard : MoonShard) -> None:
        self._apply(event, Vector2(shard.rect.center))

    def _on_event(self, event : StrEnum) -> None:
        assert self.field is not None
        throne = self.field.throne
        self._apply(event, Vector2(throne.center_x, throne.surface_y))

    def _apply(self, event : StrEnum, point : Vector2) -> None:
        preset = self.PRESETS.get(event)
        if preset is not None:
            self.world.impact(preset, point)
