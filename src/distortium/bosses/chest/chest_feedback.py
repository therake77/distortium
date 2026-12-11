from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, override

from pygame import Vector2

from distortium.bosses.boss_feedback import BossFeedback
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.entities.effects import GroundCrack, ImpactSpark
from distortium.vfx.impact import ImpactPreset
from distortium.vfx.impact_tuning import ImpactTuning

if TYPE_CHECKING:
    from distortium.bosses.chest.chest import Chest


class ChestFeedback(BossFeedback):
    '''El feedback visual y de cámara del cofre (patrón Observer): escucha sus eventos, como ``ChestAudio``.

    - Mordida (dorada): destello donde cierra la tapa y un golpe de zoom.
    - Monedas (doradas): chispa dorada al lanzarlas y en cada rebote.
    - Lluvia de gemas (roja): temblor sostenido (quake) mientras caen y, en cada gema que se rompe, grieta,
      esquirlas, polvo y un temblor corto.
    - Corona (fase 2): temblor y zoom que se aleja. Derrota: zoom y hit-stop finales.

    Las gemas y las monedas piden ``GEM_RAIN``, ``GEM_IMPACT`` y ``COIN_HIT`` por su cuenta (son proyectiles:
    el punto del impacto es el suyo). Los números salen de ``ImpactTuning`` y de ``ChestTuning``.
    '''

    GEM_RAIN : ClassVar[ImpactPreset] = ImpactTuning.GEM_RAIN
    GEM_IMPACT : ClassVar[ImpactPreset] = ImpactTuning.with_effect(
        ImpactTuning.GEM_IMPACT, GroundCrack.factory(T.GEM_CRACK_SIZE, T.GEM_CRACK_TIME, T.TELEGRAPH_RED))
    COIN_HIT : ClassVar[ImpactPreset] = ImpactTuning.with_effect(
        ImpactTuning.COIN_HIT, ImpactSpark.factory(T.COIN_SPARK_SIZE, T.COIN_SPARK_TIME, T.TELEGRAPH_GOLD))
    PRESETS : ClassVar[dict[StrEnum, ImpactPreset]] = {
        ChestEvent.BIT: ImpactTuning.with_effect(
            ImpactTuning.CHEST_BITE, ImpactSpark.factory(T.BITE_SPARK_SIZE, T.BITE_SPARK_TIME, T.TELEGRAPH_GOLD)),
        ChestEvent.COINS_THROWN: COIN_HIT,
        ChestEvent.GEM_RAIN_STARTED: GEM_RAIN,
        ChestEvent.PHASE_TWO: ImpactTuning.CHEST_PHASE_TWO,
        ChestEvent.DISSOLVED: ImpactTuning.BOSS_DEFEAT,
    }

    boss : Chest

    def bind(self, chest : Chest) -> None:
        self.boss = chest
        chest.subscribe(self._on_event)

    @override
    def point(self, event : StrEnum) -> Vector2:
        chest = self.boss
        if event == ChestEvent.BIT:
            return Vector2(chest.front_area(*T.BITE_REACH, T.BITE_OVERLAP).center)
        if event == ChestEvent.COINS_THROWN:
            return chest.mouth
        return super().point(event)
