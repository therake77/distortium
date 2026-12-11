from __future__ import annotations

from enum import StrEnum

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.frog.broken_moon_backdrop import BackdropEvent, BrokenMoonBackdrop
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.moon_shard import MoonShard, ShardEvent


class MoonAudio:
    '''Los sonidos de la luna rota (patrón Observer): escucha a los pedazos (``ShardEvent``) y al fondo
    (``BackdropEvent``) y elige qué suena, como ``FrogAudio`` con la rana.

    - Un pedazo se agrieta -> ``CRYSTAL_BREAK``; se suelta y cae -> ``STONE_RUMBLE`` (el retumbar de la piedra).
    - El reflejo se rompe -> ``CRYSTAL_BREAK`` y ``HEAVY_CRASH``.
    - La luna resplandece al morir la rana -> ``TRANSFORMATION`` (2,5 s: lo que dura casi todo el resplandor).

    Los pedazos y el fondo no saben de sonidos; ``FrogFight`` conecta este oyente.
    '''

    CUES : dict[StrEnum, tuple[SoundCue, ...]] = {
        ShardEvent.CRACKED: (SoundCue.CRYSTAL_BREAK,),
        ShardEvent.FELL: (SoundCue.STONE_RUMBLE,),
        BackdropEvent.SHATTERED: (SoundCue.CRYSTAL_BREAK, SoundCue.HEAVY_CRASH),
        BackdropEvent.FLARED: (SoundCue.TRANSFORMATION,),
    }

    sounds : SoundLibrary

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()

    def bind(self, field : MoonField, backdrop : BrokenMoonBackdrop | None = None) -> None:
        field.subscribe(self._on_shard)
        if backdrop is not None:
            backdrop.subscribe(self._on_event)

    def _on_shard(self, event : ShardEvent, shard : MoonShard) -> None:
        self._on_event(event)

    def _on_event(self, event : StrEnum) -> None:
        for cue in self.CUES.get(event, ()):
            self.sounds.play(cue)
