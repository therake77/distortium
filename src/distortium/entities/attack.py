from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from pygame import Vector2

if TYPE_CHECKING:
    from distortium.entities.base import Entity


@dataclass
class Attack:
    '''Un golpe que llega a una entidad: de dónde viene, cuánto daña, cuánto empuja y si se puede rebatir.

    Quien ataca (enemigo, jefe, proyectil, la lanza del jugador) arma uno y se lo pasa a
    ``Entity.receive_hit`` del objetivo (normalmente a través de ``Strike``). Ahí se resuelve en orden:
    1. Rebatir: si el objetivo lo rebate (``Entity.deflects``, el parry del jugador) no hay daño y se
       avisa al atacante con ``on_parried``.
    2. Daño: ``damage`` puntos de vida, si el objetivo no está invulnerable.
    3. Empuje: ``knockback`` (x: alejándose de ``origin``; y: hacia arriba) durante ``knockback_time``.
       Un ataque sin daño (``damage`` 0) solo empuja: así funcionan las ondas de los susurros.
    '''

    origin : Vector2 | None = None      # de dónde viene, en el mundo: el parry exige que venga de frente
    parryable : bool = True             # False: ataques que no se pueden rebatir
    source : Entity | None = None
    on_parried : Callable[[Entity], None] | None = None     # el atacante reacciona (se aturde, el proyectil se deshace...)
    damage : int = 0
    knockback : Vector2 = field(default_factory=Vector2)    # px/s: (alejándose del origen, hacia arriba)
    knockback_time : float = 0.15                           # s en que el empuje manda sobre el control del objetivo
    ranged : bool = False               # viene de lejos (la onda sonora): algunos objetivos lo ignoran
    resonant : bool = False             # suena verdadero (el acorde perfecto): atraviesa las defensas de los jefes que lo piden
