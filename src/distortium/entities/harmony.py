from __future__ import annotations

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.entities.health import Health, HealthEvent
from distortium.entities.parry import Parry, ParryEvent
from distortium.entities.weapon import TuningFork, WeaponHit
from distortium.shared.config import Config


class Harmony:
    '''Medidor de Armonía: sube al golpear, rebatir y recibir daño; lleno habilita el Acorde perfecto.'''

    value : float
    maximum : float
    sounds : SoundBank

    def __init__(self, weapon : TuningFork, parry : Parry, health : Health, sounds : SoundBank | None = None) -> None:
        self.value = 0.0
        self.maximum = float(Config.HARMONY_MAX)
        self.sounds = sounds if sounds is not None else SoundBank.shared()
        weapon.subscribe(self._on_hit)
        parry.subscribe(self._on_parry)
        health.subscribe(self._on_health)

    @property
    def full(self) -> bool:
        return self.value >= self.maximum

    @property
    def fraction(self) -> float:
        return self.value / self.maximum

    def add(self, amount : float) -> None:
        was_full = self.full
        self.value = min(self.maximum, self.value + amount)
        if self.full and not was_full:
            self.sounds.play(SoundCue.HARMONY_READY)

    def consume(self) -> bool:
        if not self.full:
            return False
        self.value = 0.0
        return True

    def reset(self) -> None:
        self.value = 0.0

    def _on_hit(self, hit : WeaponHit) -> None:
        if hit.result.landed:
            self.add(Config.HARMONY_PER_HIT)

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.add(Config.HARMONY_PER_PARRY)

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.add(Config.HARMONY_PER_HURT)
