from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.frog.frog_events import FrogEvent

if TYPE_CHECKING:
    from distortium.bosses.frog.frog import Frog


class FrogAudio:
    '''Los sonidos de la rana (patrón Observer): escucha sus eventos y elige qué suena.

    - El anillo dorado de la lengua (se puede rebatir) -> ``GOLDEN_CHIME``.
    - El anillo rojo del salto (hay que esquivar) -> ``RED_DISSONANCE``.
    - Lengua, aplastamiento (aterrizaje pesado y agua), croar, renacuajos y derrota: un efecto cada uno.

    Igual que ``TigerAudio``: la rana no sabe de sonidos; ``FrogFight`` conecta este oyente a la rana.
    '''

    CUES : dict[FrogEvent, tuple[SoundCue, ...]] = {
        FrogEvent.WARNED_PARRY: (SoundCue.GOLDEN_CHIME,),
        FrogEvent.WARNED_DANGER: (SoundCue.RED_DISSONANCE,),
        FrogEvent.TONGUE_LASHED: (SoundCue.TONGUE,),
        FrogEvent.SLAMMED: (SoundCue.HEAVY_LANDING, SoundCue.WATER_SPLASH),
        FrogEvent.CROAKED: (SoundCue.FROG_CROAK,),
        FrogEvent.TADPOLES_SPAWNED: (SoundCue.BUBBLE,),
        FrogEvent.DIED: (SoundCue.BOSS_DEFEAT,),
    }

    sounds : SoundLibrary

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()

    def bind(self, frog : Frog) -> None:
        frog.subscribe(self._on_event)

    def _on_event(self, event : FrogEvent) -> None:
        for cue in self.CUES.get(event, ()):
            self.sounds.play(cue)
