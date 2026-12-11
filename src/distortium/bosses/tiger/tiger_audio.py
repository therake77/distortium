from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.tiger.tiger_events import TigerEvent

if TYPE_CHECKING:
    from distortium.bosses.tiger.tiger import Tiger


class TigerAudio:
    '''Los sonidos del tigre (patrón Observer): escucha sus eventos y elige qué suena.

    - El destello dorado (se puede rebatir) -> ``GOLDEN_CHIME`` y el gruñido de la anticipación del zarpazo.
    - El destello rojo (hay que esquivar) -> ``RED_DISSONANCE``.
    - Zarpazo, embestida, choque, aterrizaje, rugido, pilares, susurros y su derrota: un efecto cada uno.

    El tigre no sabe de sonidos: avisa con ``TigerEvent`` y ``TigerFight`` conecta este oyente a cada
    tigre que aparece.
    '''

    CUES : dict[TigerEvent, tuple[SoundCue, ...]] = {
        TigerEvent.WARNED_PARRY: (SoundCue.GOLDEN_CHIME, SoundCue.TIGER_GROWL),
        TigerEvent.WARNED_DANGER: (SoundCue.RED_DISSONANCE,),
        TigerEvent.SWIPED: (SoundCue.CLAW_SWIPE,),
        TigerEvent.CHARGED: (SoundCue.TIGER_RUN,),
        TigerEvent.CRASHED: (SoundCue.HEAVY_CRASH,),
        TigerEvent.LANDED: (SoundCue.HEAVY_LANDING,),
        TigerEvent.ROARED: (SoundCue.TIGER_ROAR,),
        TigerEvent.PILLARS_RISING: (SoundCue.STONE_RUMBLE,),
        TigerEvent.WHISPERED: (SoundCue.WHISPER,),
        TigerEvent.DISSOLVED: (SoundCue.BOSS_DEFEAT,),
    }

    sounds : SoundLibrary

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()

    def bind(self, tiger : Tiger) -> None:
        tiger.subscribe(self._on_event)

    def _on_event(self, event : TigerEvent) -> None:
        for cue in self.CUES.get(event, ()):
            self.sounds.play(cue)
