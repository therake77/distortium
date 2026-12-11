from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from distortium.shared.timer import Timer


class HealthEvent(StrEnum):
    '''Lo que ``Health`` avisa a quien se suscriba (HUD, efectos, el director de la pelea).'''
    DAMAGED = "damaged"
    HEALED = "healed"
    DIED = "died"


class Health:
    '''Componente de vida reutilizable: puntos, invulnerabilidad tras un golpe y eventos.

    - ``damage`` resta vida salvo durante la invulnerabilidad (``invulnerability`` s después de cada
      golpe, o mientras ``invulnerable`` esté forzado). Devuelve si el golpe contó.
    - ``shield_for`` protege un rato por una acción propia (el acorde perfecto). Es otro timer que el de
      la invulnerabilidad tras un golpe: no hace parpadear al jugador ni se confunde con haber recibido daño.
    - ``heal`` suma vida (con decimales: la regeneración por segundo puede ser fraccionaria) sin pasar
      de ``maximum``.
    - ``kill`` la lleva a 0 de golpe, sin mirar la invulnerabilidad (el vacío no perdona: ver ``FallZone``).
    - Al llegar a 0 avisa ``DIED`` una sola vez; ``reset`` la deja como nueva.

    La entidad la actualiza en su ``update`` (ver ``Entity``). No sabe de empujes ni de parry: eso lo
    resuelve ``Entity.receive_hit``.
    '''

    maximum : float
    current : float
    invulnerability : Timer       # ventana tras recibir daño
    shield : Timer                # protección por una acción propia (el acorde perfecto), sin parpadeo
    locked : bool                 # invulnerable por decisión de otro (p. ej. el tigre tendido en la fase 2)
    listeners : list[Callable[[HealthEvent, float], None]]

    def __init__(self, maximum : float, invulnerability : float = 0.0) -> None:
        if maximum <= 0:
            raise ValueError("[Health]: la vida máxima debe ser positiva")
        self.maximum = maximum
        self.current = maximum
        self.invulnerability = Timer(invulnerability)
        self.shield = Timer(0.0)
        self.locked = False
        self.listeners = []

    @property
    def alive(self) -> bool:
        return self.current > 0

    @property
    def fraction(self) -> float:
        '''Vida restante de 0 a 1.'''
        return self.current / self.maximum

    @property
    def invulnerable(self) -> bool:
        return self.locked or self.invulnerability.active or self.shield.active

    def shield_for(self, duration : float) -> None:
        '''Invulnerable ``duration`` s por una acción propia (no por un golpe recibido).'''
        self.shield.start(max(self.shield.remaining, duration))

    def subscribe(self, listener : Callable[[HealthEvent, float], None]) -> None:
        '''``listener(evento, cantidad)``: cuánto daño o curación hubo (0 en ``DIED``).'''
        self.listeners.append(listener)

    def update(self, dt : float) -> None:
        self.invulnerability.update(dt)
        self.shield.update(dt)

    def damage(self, amount : float) -> bool:
        '''Resta ``amount`` de vida. Devuelve ``False`` si no contó (invulnerable, muerta o sin daño).'''
        if amount <= 0 or not self.alive or self.invulnerable:
            return False
        self.current = max(0.0, self.current - amount)
        self.invulnerability.start()
        self._emit(HealthEvent.DAMAGED, amount)
        if not self.alive:
            self._emit(HealthEvent.DIED, 0.0)
        return True

    def kill(self) -> bool:
        '''Muerte inmediata: ignora la invulnerabilidad y el escudo. Avisa ``DIED`` (una sola vez) y devuelve
        ``False`` si ya estaba muerta.'''
        if not self.alive:
            return False
        self.current = 0.0
        self._emit(HealthEvent.DIED, 0.0)
        return True

    def heal(self, amount : float) -> float:
        '''Suma vida sin pasar del máximo. Devuelve cuánto se curó de verdad.'''
        if amount <= 0 or not self.alive:
            return 0.0
        before = self.current
        self.current = min(self.maximum, self.current + amount)
        healed = self.current - before
        if healed > 0:
            self._emit(HealthEvent.HEALED, healed)
        return healed

    def set(self, value : float) -> None:
        '''Fija la vida sin eventos (al reiniciar una pelea o una fase).'''
        self.current = max(0.0, min(self.maximum, value))

    def reset(self) -> None:
        self.current = self.maximum
        self.invulnerability.stop()
        self.shield.stop()
        self.locked = False

    def _emit(self, event : HealthEvent, amount : float) -> None:
        for listener in list(self.listeners):
            listener(event, amount)
