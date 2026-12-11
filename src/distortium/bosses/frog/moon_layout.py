from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from typing import ClassVar

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.shared.config import Config


@dataclass(frozen=True)
class Ledge:
    '''La superficie caminable de una pieza: de ``left`` a ``right`` a la altura ``y`` (en el mundo).

    Es lo único que hace falta para preguntar si un salto llega de una pieza a otra (``MoonReach``), sea
    sobre el plano de la ``MoonLayout`` o sobre las piezas vivas del ``MoonField``.
    '''

    left : float
    right : float
    y : float

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    @property
    def width(self) -> float:
        return self.right - self.left


class MoonReach:
    '''Hasta dónde llega el jugador de una pieza a otra con lo que puede hacer: correr, saltar y un dash.

    Sale de ``Config`` (gravedad, velocidad de carrera, salto y dash) y se queda corto a propósito con las
    fracciones de ``FrogTuning`` (``MOON_REACH_*``): el aire no se controla al píxel. Se usa para armar y
    probar el plano de la arena (toda pieza debe llegar a otra) y para que ``MoonField.crack_next`` no deje
    piezas aisladas.
    '''

    GRAVITY : ClassVar[float] = Config.GRAVITY
    JUMP_SPEED : ClassVar[float] = Config.PLAYER_JUMP_SPEED
    RUN_SPEED : ClassVar[float] = Config.PLAYER_RUN_SPEED
    DASH_DISTANCE : ClassVar[float] = Config.PLAYER_DASH_SPEED * Config.PLAYER_DASH_TIME

    @classmethod
    def max_rise(cls) -> float:
        '''Cuánto sube un salto completo (~115 px) y cuánto de eso se cuenta.'''
        return cls.JUMP_SPEED ** 2 / (2.0 * cls.GRAVITY) * T.MOON_REACH_RISE

    @classmethod
    def max_gap(cls, rise : float) -> float:
        '''Hueco horizontal máximo que se salva hacia una pieza ``rise`` px más alta (negativo: más baja).
        Negativo si no se llega a esa altura.'''
        if rise > cls.max_rise():
            return -1.0
        speed = cls.JUMP_SPEED
        flight = (speed + math.sqrt(max(0.0, speed * speed - 2.0 * cls.GRAVITY * rise))) / cls.GRAVITY
        return cls.RUN_SPEED * flight * T.MOON_REACH_RUN + cls.DASH_DISTANCE * T.MOON_REACH_DASH

    @classmethod
    def can_cross(cls, start : Ledge, end : Ledge) -> bool:
        '''¿Se llega de ``start`` a ``end`` saltando desde el borde más cercano?'''
        gap = max(0.0, end.left - start.right, start.left - end.right)
        return gap <= cls.max_gap(start.y - end.y)

    @classmethod
    def linked(cls, first : Ledge, second : Ledge) -> bool:
        '''Se puede ir y volver (el sentido difícil es el de subir a la más alta).'''
        return cls.can_cross(first, second) and cls.can_cross(second, first)

    @classmethod
    def connected(cls, root : Ledge, others : Iterable[Ledge]) -> bool:
        '''¿Todas las ``others`` se alcanzan desde ``root`` pasando de pieza en pieza?'''
        pending = list(others)
        frontier = deque([root])
        while frontier and pending:
            here = frontier.popleft()
            near = [ledge for ledge in pending if cls.linked(here, ledge)]
            for ledge in near:
                pending.remove(ledge)
                frontier.append(ledge)
        return not pending


@dataclass(frozen=True)
class MoonPiece:
    '''Un pedazo de la luna en el plano de la arena (datos, sin lógica).

    ``x`` es el borde izquierdo del dibujo, relativo al borde izquierdo de la arena; ``top`` es la altura de
    la superficie caminable relativa al nivel del agua (negativa: más arriba). ``scale`` reduce el PNG al
    cargarlo (el arte viene grande). ``throne`` marca el pedazo más grande, donde se sienta la rana: nunca se
    agrieta.
    '''

    image : str
    x : float
    top : float
    scale : float = 1.0
    throne : bool = False


@dataclass(frozen=True)
class MoonLayout:
    '''El plano de la luna rota: dónde va cada pedazo (relativo al origen de la arena) y con qué dibujo.

    Se arma a mano (``standard``) mirando el alcance del jugador (``MoonReach``): cada pieza llega a otra y
    todas se alcanzan desde el trono, como pide ``MoonLayout.connected``. La primera de la lista es la de
    la entrada: el jugador aparece (o reaparece) encima de ella, al nivel del agua.
    '''

    SPRITE_DIR : ClassVar[str] = "sprites/rana/luna/"
    SURFACE_INSET : ClassVar[int] = 6           # px del PNG (sin escalar) entre su borde superior y la superficie

    pieces : tuple[MoonPiece, ...]

    @classmethod
    def standard(cls) -> MoonLayout:
        '''La arena del jefe 3: la entrada a la izquierda al nivel del agua, el trono en el medio, y pedazos
        más chicos a distintas alturas (los de arriba se alcanzan de un salto desde sus vecinos).'''
        sprite = cls.SPRITE_DIR
        return cls((
            MoonPiece(sprite + "pedazo_3.png", x=40, top=0, scale=0.58),                       # entrada
            MoonPiece(sprite + "pedazo_1.png", x=300, top=-95, scale=0.9),                     # sobre el hueco
            MoonPiece(sprite + "pedazo_5.png", x=410, top=-24, scale=0.8, throne=True),        # el trono
            MoonPiece(sprite + "pedazo_2.png", x=1110, top=-125, scale=0.55),                  # sobre el trono
            MoonPiece(sprite + "pedazo_4.png", x=1290, top=-80, scale=0.42),                   # a la derecha
            MoonPiece(sprite + "pedazo_1.png", x=330, top=60, scale=0.9),                      # bajo el hueco
        ))

    @property
    def entry(self) -> MoonPiece:
        return self.pieces[0]

    @property
    def throne(self) -> MoonPiece:
        return next(piece for piece in self.pieces if piece.throne)
