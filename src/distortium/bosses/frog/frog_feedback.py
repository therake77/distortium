from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, override

from pygame import Vector2

from distortium.bosses.boss_feedback import BossFeedback
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.entities.effects import GroundWave, Splash
from distortium.vfx.impact import EffectFactory, ImpactPreset
from distortium.vfx.impact_tuning import ImpactTuning

if TYPE_CHECKING:
    from distortium.bosses.frog.frog import Frog


class FrogFeedback(BossFeedback):
    '''El feedback visual y de cámara de la rana (patrón Observer): escucha sus eventos, como ``FrogAudio``.

    - Lengua (dorada): salpicadura en la boca.
    - Aplastamiento (rojo, no se rebate): temblor sostenido (quake), golpe de zoom, polvo de gotas, salpicadura y
      una onda roja que corre por el suelo.
    - Croar: el zoom se aleja un poco, en pulso. Renacuajos: salpicadura pequeña al nacer y al deshacerse.
    - Derrota: zoom y hit-stop finales.

    Los renacuajos piden ``TADPOLE_POP`` por su cuenta al deshacerse (el punto del impacto es el suyo). Los
    números salen de ``ImpactTuning`` y de ``FrogTuning``.
    '''

    TADPOLE_POP : ClassVar[ImpactPreset] = ImpactTuning.with_effect(
        ImpactTuning.TADPOLE_POP, Splash.factory(T.TADPOLE_SPLASH_SIZE, T.TADPOLE_SPLASH_TIME, ImpactTuning.WATER))
    PRESETS : ClassVar[dict[StrEnum, ImpactPreset]] = {
        FrogEvent.TONGUE_LASHED: ImpactTuning.with_effect(
            ImpactTuning.FROG_TONGUE, Splash.factory(T.SPLASH_SIZE, T.SPLASH_TIME, ImpactTuning.WATER)),
        FrogEvent.SLAMMED: ImpactTuning.with_effect(
            ImpactTuning.FROG_SLAM, GroundWave.factory(T.SLAM_WAVE_SIZE, T.SLAM_WAVE_TIME, T.GLINT_DANGER)),
        FrogEvent.CROAKED: ImpactTuning.FROG_CROAK,
        FrogEvent.TADPOLES_SPAWNED: TADPOLE_POP,
        FrogEvent.DIED: ImpactTuning.BOSS_DEFEAT,
    }
    EXTRAS : ClassVar[dict[StrEnum, tuple[EffectFactory, ...]]] = {
        FrogEvent.SLAMMED: (Splash.factory(T.SPLASH_SIZE, T.SPLASH_TIME, ImpactTuning.WATER),),
    }

    boss : Frog

    def bind(self, frog : Frog) -> None:
        self.boss = frog
        frog.subscribe(self._on_event)

    @override
    def point(self, event : StrEnum) -> Vector2:
        frog = self.boss
        if event in (FrogEvent.TONGUE_LASHED, FrogEvent.CROAKED):
            return frog.mouth_world()
        if event in (FrogEvent.SLAMMED, FrogEvent.TADPOLES_SPAWNED):
            box = frog.rect
            return Vector2(box.centerx, box.bottom)
        return super().point(event)
