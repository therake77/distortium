from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


class Brain(ABC):
    '''Componente que decide qué hace una entidad en cada paso.

    Lee lo que necesite de la entidad y del mundo, y escribe ``entity.body.velocity``
    (y ``entity.facing``). No mueve la posición: de eso se encarga la física.
    '''

    @abstractmethod
    def update(self, dt : float, entity : Entity, world : World) -> None:
        pass
