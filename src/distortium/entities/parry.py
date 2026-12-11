from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.entities.attack import Attack
    from distortium.entities.base import Entity


class ParryPhase(StrEnum):
    READY = "ready"            # puede iniciar un parry
    ACTIVE = "active"          # ventana en que un ataque que llega se rebate
    RECOVERY = "recovery"      # expuesto: no puede volver a rebatir hasta que termine


class ParryEvent(StrEnum):
    '''Lo que ``Parry`` avisa a quien se suscriba (UI, sonido, efectos).'''
    STARTED = "started"
    SUCCEEDED = "succeeded"
    WHIFFED = "whiffed"        # la ventana terminó sin rebatir nada


@dataclass
class ParryParams:
    '''Números del parry. Por defecto salen de ``Config``.'''

    window : float
    recovery_fail : float
    recovery_success : float
    frontal_only : bool
    locks_on_ground : bool

    @classmethod
    def from_config(cls) -> ParryParams:
        return cls(
            window=Config.PARRY_WINDOW,
            recovery_fail=Config.PARRY_RECOVERY_FAIL,
            recovery_success=Config.PARRY_RECOVERY_SUCCESS,
            frontal_only=Config.PARRY_FRONTAL_ONLY,
            locks_on_ground=Config.PARRY_LOCKS_ON_GROUND,
        )


class Parry:
    '''Mecánica de rebatir: iniciar, ventana activa, recuperación y resolución de ataques.

    Fases: ``READY`` -> ``ACTIVE`` (``window`` s) -> ``RECOVERY`` -> ``READY``.
    - Si un ataque llega durante ``ACTIVE`` y ``try_deflect`` lo acepta, se rebate: la ventana se corta
      y la recuperación es corta (``recovery_success``) para dejar contraatacar.
    - Si la ventana se agota sin rebatir nada, la recuperación es larga (``recovery_fail``).

    No sabe de teclas ni de movimiento: ``PlayerController`` la inicia y decide qué bloquea mientras dura.
    La retroalimentación (UI, sonido, destellos) no vive aquí: se engancha con ``subscribe``, que recibe
    un ``ParryEvent`` cada vez que algo ocurre.
    '''

    params : ParryParams
    window : Timer
    recovery : Timer
    listeners : list[Callable[[ParryEvent], None]]
    last : ParryEvent | None        # lo último que pasó (la recuperación se ve distinta si rebatió o falló)

    def __init__(self, params : ParryParams | None = None) -> None:
        self.params = params if params is not None else ParryParams.from_config()
        self.window = Timer(self.params.window)
        self.recovery = Timer(self.params.recovery_fail)
        self.listeners = []
        self.last = None

    @property
    def phase(self) -> ParryPhase:
        if self.window.active:
            return ParryPhase.ACTIVE
        if self.recovery.active:
            return ParryPhase.RECOVERY
        return ParryPhase.READY

    @property
    def busy(self) -> bool:
        '''Ya está rebatiendo o recuperándose: no puede iniciar otro.'''
        return self.phase != ParryPhase.READY

    def subscribe(self, listener : Callable[[ParryEvent], None]) -> None:
        self.listeners.append(listener)

    def start(self) -> bool:
        '''Inicia un parry si está listo. Devuelve si arrancó.'''
        if self.busy:
            return False
        self.window.start()
        self._emit(ParryEvent.STARTED)
        return True

    def update(self, dt : float) -> None:
        was_active = self.window.active
        self.window.update(dt)
        self.recovery.update(dt)
        # Un parry exitoso corta la ventana con ``window.stop()``, así que aquí solo llega la que se agotó sola
        if was_active and not self.window.active:
            self.recovery.start(self.params.recovery_fail)
            self._emit(ParryEvent.WHIFFED)

    def try_deflect(self, attack : Attack, entity : Entity) -> bool:
        '''¿Se rebate este ataque? ``entity`` es quien rebate (para saber hacia dónde mira).

        Devuelve ``True`` si estaba en ventana activa, el ataque es rebatible y (si ``frontal_only``)
        viene del lado al que mira. En ese caso avisa al atacante con ``attack.on_parried``.
        '''
        if not self.window.active or not attack.parryable:
            return False
        if self.params.frontal_only and attack.origin is not None:
            if (attack.origin.x - entity.center.x) * entity.facing < 0:
                return False
        self.window.stop()
        self.recovery.start(self.params.recovery_success)
        self._emit(ParryEvent.SUCCEEDED)
        if attack.on_parried is not None:
            attack.on_parried(entity)
        return True

    @property
    def succeeded(self) -> bool:
        '''¿El último parry rebatió algo?'''
        return self.last == ParryEvent.SUCCEEDED

    def _emit(self, event : ParryEvent) -> None:
        self.last = event
        for listener in list(self.listeners):
            listener(event)
