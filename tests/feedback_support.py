'''Espías de audio para las pruebas del feedback de los jefes: anotan también los bucles y sus canales.'''
from __future__ import annotations

from distortium.audio.sound_cue import SoundCue
from tests.conftest import RecordingSounds


class FakeChannel:
    '''Un canal de bucle falso: ``stop`` lo apaga.'''

    def __init__(self) -> None:
        self.busy = True

    def stop(self) -> None:
        self.busy = False

    def get_busy(self) -> bool:
        return self.busy


class LoopSounds(RecordingSounds):
    '''``RecordingSounds`` con ``loop``: anota qué bucles se pidieron y deja ver sus canales.'''

    def __init__(self) -> None:
        super().__init__()
        self.looped : list[SoundCue] = []
        self.channels : list[FakeChannel] = []

    def loop(self, cue : SoundCue) -> FakeChannel:
        self.looped.append(cue)
        channel = FakeChannel()
        self.channels.append(channel)
        return channel

    @property
    def open_loops(self) -> int:
        return sum(1 for channel in self.channels if channel.busy)
