from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from distortium.entities.health import Health, HealthEvent
from distortium.entities.parry import Parry, ParryEvent
from distortium.entities.weapon import TuningFork, WeaponHit
from distortium.shared.config import Config


class HarmonyEvent(StrEnum):
    '''Lo que ``Harmony`` avisa a quien se suscriba (sonido, partículas, HUD).'''
    READY = "ready"            # se llenó: el acorde perfecto está disponible
    SPENT = "spent"            # se gastó: salió el acorde perfecto


class Harmony:
    '''Medidor de Armonía (patrón Observer): sube al golpear, rebatir y recibir daño; lleno, habilita el
    acorde perfecto (``PerfectChord``).

    Escucha al diapasón (``HARMONY_PER_HIT`` por golpe que daña), al parry (``HARMONY_PER_PARRY`` por
    rebatir) y, con ``watch``, a la vida del jugador (``HARMONY_PER_HURT`` por golpe recibido: perder
    también afina). Llega hasta ``HARMONY_MAX``. ``consume`` lo vacía si estaba lleno (sale el acorde).

    Avisa con ``HarmonyEvent`` a sus suscriptores; no suena ni dibuja nada: eso lo hacen ``CombatAudio``,
    ``CombatParticles`` y el HUD escuchando o leyendo.
    '''

    value : float
    maximum : float
    listeners : list[Callable[[HarmonyEvent], None]]

    def __init__(self, weapon : TuningFork, parry : Parry, maximum : float = Config.HARMONY_MAX) -> None:
        self.value = 0.0
        self.maximum = float(maximum)
        self.listeners = []
        weapon.subscribe(self._on_hit)
        parry.subscribe(self._on_parry)

    def watch(self, health : Health) -> None:
        '''Escucha también la vida del jugador (se conecta aparte: el controlador no tiene la vida).'''
        health.subscribe(self._on_health)

    def subscribe(self, listener : Callable[[HarmonyEvent], None]) -> None:
        self.listeners.append(listener)

    @property
    def full(self) -> bool:
        return self.value >= self.maximum

    @property
    def fraction(self) -> float:
        '''Cuánto está lleno, de 0 a 1.'''
        return self.value / self.maximum

    def add(self, amount : float) -> None:
        '''Suma ``amount`` sin pasar del máximo; avisa ``READY`` al llenarse.'''
        was_full = self.full
        self.value = min(self.maximum, self.value + amount)
        if self.full and not was_full:
            self._emit(HarmonyEvent.READY)

    def consume(self) -> bool:
        '''Si está lleno, lo vacía, avisa ``SPENT`` y devuelve True; si no, no cambia nada.'''
        if not self.full:
            return False
        self.value = 0.0
        self._emit(HarmonyEvent.SPENT)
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

    def _emit(self, event : HarmonyEvent) -> None:
        for listener in list(self.listeners):
            listener(event)
