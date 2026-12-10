from __future__ import annotations

from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.entities.effects import MistEffect, RingEffect
from distortium.entities.parry import Parry, ParryEvent
from distortium.render.renderer import Color
from distortium.shared.config import Config
from distortium.vfx.particles.particle_tuning import ParticleTuning

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


class ParryFeedback:
    '''Observador del parry exitoso: destello dorado, congelamiento corto, temblor y campana.'''

    GOLD: Color = (242, 206, 116, 240)
    FLASH: Color = (255, 250, 224, 255)
    FREEZE_TIME: float = Config.HIT_STOP
    SHAKE_AMOUNT: float = Config.HIT_SHAKE * 2.0
    PURE_NOTE: int = 12

    parry: Parry
    sound_bank: SoundBank | None
    world: World | None
    target: Entity | None
    origin: Vector2 | None
    triggered_count: int

    def __init__(
        self,
        parry: Parry,
        *,
        world: World | None = None,
        target: Entity | None = None,
        origin: Vector2 | None = None,
        sound_bank: SoundBank | None = None,
    ) -> None:
        self.parry = parry
        self.sound_bank = sound_bank
        self.world = world
        self.target = target
        self.origin = Vector2(origin) if origin is not None else None
        self.triggered_count = 0
        parry.subscribe(self.on_parry)

    def bind(self, target: Entity, world: World) -> None:
        self.target = target
        self.world = world

    def on_parry(self, event: ParryEvent) -> None:
        if event != ParryEvent.SUCCEEDED:
            return
        self.triggered_count += 1
        bank = self.sound_bank if self.sound_bank is not None else SoundBank.shared()
        bank.play(SoundCue.GOLDEN_CHIME)
        bank.play_note(self.PURE_NOTE)
        if self.world is None:
            return
        point = self._flash_point()
        self.world.add(RingEffect(self.world.vfx, point, 6, 46, 0.24, self.GOLD, width=3, frames=7))
        self.world.add(RingEffect(self.world.vfx, point, 3, 28, 0.16, self.FLASH, width=4, frames=5))
        self.world.add(MistEffect(self.world.vfx, point, 4, 24, 0.18, self.GOLD, frames=5))
        self.world.particles.burst(ParticleTuning.PARRY, point)
        self.world.freeze(self.FREEZE_TIME)
        self.world.shake(self.SHAKE_AMOUNT)

    def _flash_point(self) -> Vector2:
        if self.target is not None:
            return Vector2(self.target.center.x + self.target.facing * 12.0, self.target.center.y)
        if self.origin is not None:
            return Vector2(self.origin)
        return Vector2(0, 0)
