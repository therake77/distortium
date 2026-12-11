from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from pygame import Rect

from distortium.camera.behaviors import FramePair

if TYPE_CHECKING:
    from distortium.bosses.boss_fight import BossFight
    from distortium.entities.base import Entity


class ArenaFrame:
    '''Qué encuadra la cámara en una arena: el jugador y el jefe de la pelea.

    Cada pelea guarda a su jefe en un atributo propio (``tiger``, ``chest``, ``frog``). El jefe se encuadra
    mientras exista: al deshacerse queda solo el jugador y el zoom vuelve al máximo de la arena.
    '''

    BOSS_ATTRIBUTES : ClassVar[tuple[str, ...]] = ("tiger", "chest", "frog")

    player : Entity
    boss : Entity | None

    def __init__(self, player : Entity, fight : BossFight) -> None:
        self.player = player
        self.boss = next((boss for name in self.BOSS_ATTRIBUTES if (boss := getattr(fight, name, None)) is not None), None)

    def rects(self) -> list[Rect]:
        found = [Rect(self.player.rect)]
        if self.boss is not None and self.boss.alive:
            found.append(Rect(self.boss.rect))
        return found

    def pair(self) -> FramePair:
        return FramePair(self.rects)
