from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.chest.chest_events import ChestEvent

if TYPE_CHECKING:
    from distortium.bosses.chest.chest import Chest


class ChestAudio:
    '''Los sonidos del cofre (patrón Observer): escucha sus eventos y elige qué suena, como ``TigerAudio``.

    - El destello dorado (mordida, monedas: se pueden rebatir) -> ``GOLDEN_CHIME``.
    - El destello rojo (lluvia de gemas: hay que esquivarla) -> ``RED_DISSONANCE``.

    "Lo verdadero resuena" no pasa por aquí: acertarle a la perla da la nota pura de la resonancia y
    golpear lo falso (la caja cerrada, el espejo, gemas, monedas) suena opaco, ambos desde ``CombatAudio``.
    '''

    CUES : dict[ChestEvent, SoundCue] = {
        ChestEvent.WARNED_PARRY: SoundCue.GOLDEN_CHIME,
        ChestEvent.WARNED_DANGER: SoundCue.RED_DISSONANCE,
    }

    sounds : SoundLibrary

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()

    def bind(self, chest : Chest) -> None:
        chest.subscribe(self._on_event)

    def _on_event(self, event : ChestEvent) -> None:
        cue = self.CUES.get(event)
        if cue is not None:
            self.sounds.play(cue)
