from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from pygame import Rect

from distortium.entities.player import Player
from distortium.levels.level_events import LevelEvents
from distortium.world.base import World

if TYPE_CHECKING:
    from distortium.levels.boss_encounter import BossEncounter


class Level(Protocol):
    '''Lo que la escena de juego necesita de un nivel: su mundo, el jugador que sigue la cámara, los
    límites del nivel en píxeles (para la cámara) y el canal de eventos (``LevelEvents``: encierro en
    la arena, checkpoint, nivel completo, jugador muerto).

    Cada nivel se construye con ``(assets, input_state, session)``; ver ``LevelRegistry``.
    '''

    world : World
    player : Player
    bounds : Rect
    events : LevelEvents
    encounter : BossEncounter
