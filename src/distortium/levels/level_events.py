from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pygame import Rect, Vector2

if TYPE_CHECKING:
    from distortium.bosses.boss_info import BossInfo
    from distortium.entities.player import Player


@dataclass(frozen=True)
class LevelEvent:
    '''Algo que pasó en un nivel y que puede importarle a quien lo juega (la escena, la partida).

    El nivel solo avisa: no sabe qué pasa después (mover la cámara, guardar el checkpoint, pasar de
    piso, reintentar). Cada tipo de evento es una subclase con sus datos.
    '''


@dataclass(frozen=True)
class ArenaLocked(LevelEvent):
    '''ARENA_LOCKED: el jugador quedó encerrado en una arena. ``rect``: la zona de la arena en el mundo.'''

    rect : Rect


@dataclass(frozen=True)
class CheckpointReached(LevelEvent):
    '''CHECKPOINT: si el jugador muere, el nivel se reconstruye con él en ``position`` (esquina de la hitbox).'''

    position : Vector2


@dataclass(frozen=True)
class BossDefeated(LevelEvent):
    '''BOSS_DEFEATED: el jefe del piso se deshizo (la arena quedó despejada). ``info``: quién era, para el
    cartel de victoria. Llega antes que ``LevelCompleted``, que espera la pausa de ``BossEncounter``.'''

    info : BossInfo


@dataclass(frozen=True)
class LevelCompleted(LevelEvent):
    '''COMPLETED: el nivel terminó (el jefe del piso se deshizo).'''


@dataclass(frozen=True)
class KeyCollected(LevelEvent):
    '''KEY_COLLECTED: el jugador recogió la llave temática del piso.'''

    key_id : str


@dataclass(frozen=True)
class PlayerDied(LevelEvent):
    '''PLAYER_DIED: el jugador murió y terminó de ceder a la niebla.'''


class LevelEvents:
    '''Canal de eventos de un nivel (patrón Observer).

    Lo que pasa dentro del nivel (``BossEncounter``, el jugador) se emite aquí y quien juega el nivel
    (``GameplayScene``) se suscribe. Los oyentes se llaman en el momento, dentro del paso de
    simulación: no deben cambiar de escena en el acto, solo pedirlo (``SceneManager.change``).
    '''

    listeners : list[Callable[[LevelEvent], None]]

    def __init__(self) -> None:
        self.listeners = []

    def subscribe(self, listener : Callable[[LevelEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : LevelEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    def watch_player(self, player : Player) -> None:
        '''Emite ``PlayerDied`` cuando ``player`` termina de ceder a la niebla.'''
        player.mist_yield.subscribe(lambda: self.emit(PlayerDied()))
