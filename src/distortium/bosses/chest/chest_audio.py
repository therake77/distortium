from __future__ import annotations

from typing import TYPE_CHECKING

from pygame.mixer import Channel

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.entities.health import HealthEvent

if TYPE_CHECKING:
    from distortium.bosses.chest.chest import Chest


class ChestAudio:
    '''Los sonidos del cofre (patrón Observer): escucha sus eventos y elige qué suena, como ``TigerAudio``.

    - El destello dorado (mordida, monedas: se pueden rebatir) -> ``GOLDEN_CHIME``.
    - El destello rojo (lluvia de gemas: hay que esquivarla) -> ``RED_DISSONANCE``.
    - Mordida, monedas (y cada rebote), corona y derrota: un efecto cada uno.
    - Lluvia de gemas: el silbido de las gemas al caer, el temblor del suelo en bucle (``GROUND_TREMOR``) desde
      ``GEM_RAIN_STARTED`` hasta ``GEM_RAIN_ENDED`` y el cristal de cada gema que se rompe. El bucle también se
      corta si el cofre se deshace o si el profesor muere en medio de la lluvia: no queda ningún canal colgado.

    "Lo verdadero resuena" no pasa por aquí: acertarle a la perla da la nota pura de la resonancia y
    golpear lo falso (la caja cerrada, el espejo, gemas, monedas) suena opaco, ambos desde ``CombatAudio``.
    '''

    CUES : dict[ChestEvent, tuple[SoundCue, ...]] = {
        ChestEvent.WARNED_PARRY: (SoundCue.GOLDEN_CHIME,),
        ChestEvent.WARNED_DANGER: (SoundCue.RED_DISSONANCE,),
        ChestEvent.GEM_RAIN_STARTED: (SoundCue.GEM_WHISTLE,),
        ChestEvent.GEM_BROKE: (SoundCue.CRYSTAL_BREAK,),
        ChestEvent.BIT: (SoundCue.CHEST_BITE,),
        ChestEvent.COINS_THROWN: (SoundCue.COINS_THROW,),
        ChestEvent.COIN_BOUNCED: (SoundCue.COIN_BOUNCE,),
        ChestEvent.PHASE_TWO: (SoundCue.TRANSFORMATION,),
        ChestEvent.DISSOLVED: (SoundCue.BOSS_DEFEAT,),
    }
    TREMOR_STARTS : tuple[ChestEvent, ...] = (ChestEvent.GEM_RAIN_STARTED,)
    TREMOR_STOPS : tuple[ChestEvent, ...] = (ChestEvent.GEM_RAIN_ENDED, ChestEvent.DISSOLVED)

    sounds : SoundLibrary
    tremor : Channel | None

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.tremor = None

    def bind(self, chest : Chest) -> None:
        chest.subscribe(self._on_event)
        health = chest.target.health
        if health is not None:
            health.subscribe(self._on_target_health)

    def _on_event(self, event : ChestEvent) -> None:
        for cue in self.CUES.get(event, ()):
            self.sounds.play(cue)
        if event in self.TREMOR_STARTS:
            self._start_tremor()
        elif event in self.TREMOR_STOPS:
            self._stop_tremor()

    def _on_target_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DIED:
            self._stop_tremor()

    def _start_tremor(self) -> None:
        self._stop_tremor()
        self.tremor = self.sounds.loop(SoundCue.GROUND_TREMOR)

    def _stop_tremor(self) -> None:
        if self.tremor is not None:
            self.sounds.release(self.tremor)
            self.tremor = None
