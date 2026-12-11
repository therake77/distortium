from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from pygame import Vector2

if TYPE_CHECKING:
    from distortium.entities.player import Player
    from distortium.world.base import World


@runtime_checkable
class TutorialHost(Protocol):
    '''Un nivel que admite el tutorial: tiene un mundo, el jugador y el punto del suelo donde va el atril
    de práctica (``tutorial_stand``). Hoy solo lo cumple ``FloorOneLevel``.'''

    world : World
    player : Player

    @property
    def tutorial_stand(self) -> Vector2: ...
