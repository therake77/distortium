from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.tiger.tiger_events import TigerEvent

if TYPE_CHECKING:
    from distortium.bosses.tiger.tiger import Tiger


class TigerAudio:
    '''Los sonidos del tigre (patrón Observer): escucha sus eventos y elige qué suena.

    - El destello dorado (se puede rebatir) -> ``GOLDEN_CHIME``.
    - El destello rojo (hay que esquivar) -> ``RED_DISSONANCE``.

    El tigre no sabe de sonidos: avisa con ``TigerEvent`` y ``TigerFight`` conecta este oyente a cada
    tigre que aparece.
    '''

    CUES : dict[TigerEvent, SoundCue] = {
        TigerEvent.WARNED_PARRY: SoundCue.GOLDEN_CHIME,
        TigerEvent.WARNED_DANGER: SoundCue.RED_DISSONANCE,
    }

    sounds : SoundLibrary

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()

    def bind(self, tiger : Tiger) -> None:
        tiger.subscribe(self._on_event)

    def _on_event(self, event : TigerEvent) -> None:
        cue = self.CUES.get(event)
        if cue is not None:
            self.sounds.play(cue)
