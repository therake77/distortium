from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, override

from pygame import Vector2

from distortium.bosses.boss_feedback import BossFeedback
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.entities.effects import (
    ClawSlash,
    GroundCrack,
    GroundWave,
    ImpactSpark,
    SpeedLines,
)
from distortium.vfx.impact import EffectFactory, ImpactPreset
from distortium.vfx.impact_tuning import ImpactTuning

if TYPE_CHECKING:
    from distortium.bosses.tiger.tiger import Tiger


class TigerFeedback(BossFeedback):
    '''El feedback visual y de cámara del tigre (patrón Observer): escucha sus eventos, como ``TigerAudio``.

    - Zarpazo (dorado: se puede rebatir): el zarpazo delante de la garra; si acierta, golpe seco (hit-stop,
      temblor, zoom) y el jugador sale despedido más lejos que con el golpe normal.
    - Embestida, choque y salto (rojos: no se rebaten): líneas de velocidad, onda y grieta en el suelo y
      temblor sostenido (quake) o golpe de zoom, según el ataque.
    - Rugido y pilares: temblor y polvo.

    Los números salen de ``ImpactTuning`` y de ``TigerTuning``; el tigre no sabe de ninguno.
    '''

    PRESETS : ClassVar[dict[StrEnum, ImpactPreset]] = {
        TigerEvent.SWIPED: ImpactTuning.with_effect(
            ImpactTuning.TIGER_SWIPE, ClawSlash.factory(T.CLAW_SIZE, T.CLAW_TIME, T.GLINT_PARRY)),
        TigerEvent.CLAW_HIT: ImpactTuning.with_effect(
            ImpactTuning.TIGER_CLAW_HIT, ImpactSpark.factory(T.CLAW_HIT_SIZE, T.CLAW_HIT_TIME, T.GLINT_DANGER)),
        TigerEvent.CHARGED: ImpactTuning.with_effect(
            ImpactTuning.TIGER_CHARGE, SpeedLines.factory(0, T.SPEED_LINES_TIME, T.GLINT_DANGER)),
        TigerEvent.CRASHED: ImpactTuning.with_effect(
            ImpactTuning.TIGER_CRASH, GroundWave.factory(T.GROUND_WAVE_SIZE, T.GROUND_WAVE_TIME, T.GLINT_DANGER)),
        TigerEvent.LANDED: ImpactTuning.with_effect(
            ImpactTuning.TIGER_LAND, GroundWave.factory(T.GROUND_WAVE_SIZE, T.GROUND_WAVE_TIME, T.GLINT_DANGER)),
        TigerEvent.ROARED: ImpactTuning.with_effect(
            ImpactTuning.TIGER_ROAR, SpeedLines.factory(0, T.SPEED_LINES_TIME, (236, 228, 220))),
        TigerEvent.PILLARS_RISING: ImpactTuning.TIGER_PILLARS,
        TigerEvent.DISSOLVED: ImpactTuning.BOSS_DEFEAT,
    }
    EXTRAS : ClassVar[dict[StrEnum, tuple[EffectFactory, ...]]] = {
        TigerEvent.CRASHED: (GroundCrack.factory(T.GROUND_CRACK_SIZE, T.GROUND_CRACK_TIME, T.GLINT_DANGER),),
        TigerEvent.LANDED: (GroundCrack.factory(T.GROUND_CRACK_SIZE, T.GROUND_CRACK_TIME, T.GLINT_DANGER),),
    }

    boss : Tiger

    def bind(self, tiger : Tiger) -> None:
        self.boss = tiger
        tiger.subscribe(self._on_event)

    @override
    def _on_event(self, event : StrEnum) -> None:
        super()._on_event(event)
        if event == TigerEvent.CLAW_HIT:
            self._recoil()

    @override
    def point(self, event : StrEnum) -> Vector2:
        tiger = self.boss
        box = tiger.rect
        if event == TigerEvent.SWIPED:
            return Vector2(tiger.front_area(*T.SWIPE_REACH, 60).center)
        if event == TigerEvent.CLAW_HIT:
            return Vector2(tiger.target.center)
        if event == TigerEvent.CRASHED:
            return Vector2(box.right if tiger.facing > 0 else box.left, box.bottom)
        if event == TigerEvent.LANDED:
            return Vector2(box.centerx, box.bottom)
        if event == TigerEvent.ROARED:
            return tiger.mouth
        if event == TigerEvent.PILLARS_RISING:
            return Vector2(tiger.arena.center_x, tiger.arena.floor_y)
        return super().point(event)

    def _recoil(self) -> None:
        '''El zarpazo que acierta lanza al jugador más lejos que el golpe común (``Entity.knock_back``).'''
        target = self.boss.target
        away = 1 if target.center.x >= self.boss.center.x else -1
        target.knock_back(Vector2(away * T.CLAW_RECOIL[0], -T.CLAW_RECOIL[1]), T.CLAW_RECOIL_TIME)
