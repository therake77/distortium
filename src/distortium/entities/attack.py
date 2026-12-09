from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pygame import Vector2

if TYPE_CHECKING:
    from distortium.entities.base import Entity


@dataclass
class Attack:
    '''Contrato mínimo de un ataque que se puede rebatir.

    Quien ataca (enemigo, jefe, proyectil) arma uno y se lo pasa a ``Parry.try_deflect`` del defensor
    antes de aplicar el daño: si devuelve ``True`` el ataque fue rebatido y no debe dañar.

    Los campos de daño, empuje, etc. se suman cuando exista el sistema de combate.
    '''

    origin : Vector2 | None = None      # de dónde viene, en el mundo: sirve para exigir que venga de frente
    parryable : bool = True             # False: ataques que no se pueden rebatir
    source : Entity | None = None
    on_parried : Callable[[Entity], None] | None = None     # el atacante reacciona (devuelve el proyectil, se aturde...)
