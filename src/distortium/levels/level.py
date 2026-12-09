from typing import Protocol

from pygame import Rect

from distortium.entities.player import Player
from distortium.world.base import World


class Level(Protocol):
    '''Lo que el juego necesita de una escena: su mundo, el jugador que sigue la cámara y los
    límites del nivel en píxeles (para la cámara).

    Cada escena se construye con ``(assets, input_state)``; ver ``LevelRegistry``.
    '''

    world : World
    player : Player
    bounds : Rect
