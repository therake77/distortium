from __future__ import annotations

import random
from typing import override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.chest.chest_fight import ChestFight
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_sprites import ChestSprites
from distortium.bosses.chest.chest_tuning import ChestTuning
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.levels.arena import Arena, ArenaBuilder
from distortium.world.background.gloom_layer import GloomLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer


class ChestArena(Arena[ChestFight]):
    '''La arena del jefe 2 ya armada (el producto de ``ChestArenaBuilder``): una sala simétrica, con un
    tablón a cada lado, donde el cofre y su espejo se intercambian. La pelea es ``ChestFight``, con la
    marca de la barra en ``PHASE_TWO_AT`` (ver ``Arena`` para cómo la usa el nivel).'''

    chest_spawn_x : float
    skeleton : Skeleton
    sprites : ChestSprites

    def __init__(
            self,
            rect : Rect,
            bounds : ArenaBounds,
            entry_x : float,
            player_spawn : Vector2,
            chest_spawn_x : float,
            gate : TileLayer,
            gloom : GloomLayer | None,
            ceiling : SlidingLayer | None,
            ceiling_lift : float,
            skeleton : Skeleton,
            sprites : ChestSprites,
            seed : int | None
        ) -> None:
        super().__init__(rect, bounds, entry_x, player_spawn, gate, gloom, ceiling, ceiling_lift, seed)
        self.chest_spawn_x = chest_spawn_x
        self.skeleton = skeleton
        self.sprites = sprites

    @property
    @override
    def phase_mark(self) -> float:
        return ChestTuning.PHASE_TWO_AT

    @override
    def create_fight(self, world : World, player : Player) -> ChestFight:
        return ChestFight(world, player, self.bounds, self.chest_spawn_x, self.skeleton, self.sprites,
                          random.Random(self.seed))


class ChestArenaBuilder(ArenaBuilder[ChestArena]):
    '''Arma la arena del jefe 2 en un origen dado (patrón Builder, sobre ``ArenaBuilder``).

    La misma arena sirve al final del piso 2 (``FloorTwoLevel``) y sola, para el desafío
    (``BossTwoArenaLevel``). Su mapa (``grid``) suma un tablón one-way a cada lado, simétricos: el
    espejo de la fase 2 refleja al cofre respecto del centro.
    '''

    CHEST_SPAWN_X : int = 1140
    PLATFORM_RISE : int = 3                 # filas por encima del suelo de los tablones
    PLATFORM_COLUMNS : tuple[int, int] = (6, 12)    # columnas del tablón izquierdo [desde, hasta); el derecho, espejado

    @classmethod
    @override
    def grid(cls, rows : int, floor_row : int) -> list[str]:
        grid = super().grid(rows, floor_row)
        y = floor_row - cls.PLATFORM_RISE
        if 0 <= y < rows:
            row = list(grid[y])
            for col in range(*cls.PLATFORM_COLUMNS):
                row[col] = "="
                row[cls.COLUMNS - 1 - col] = "="
            grid[y] = "".join(row)
        return grid

    @override
    def build(self) -> ChestArena:
        return ChestArena(
            rect=self._rect(),
            bounds=self._bounds(),
            entry_x=self._entry_x(),
            player_spawn=self._player_spawn(),
            chest_spawn_x=self.origin_x + self.CHEST_SPAWN_X,
            gate=self._gate(),
            gloom=self._gloom(),
            ceiling=self.ceiling,
            ceiling_lift=self.ceiling_lift,
            # El esqueleto y las imágenes se cargan ahora (con el nivel, bajo el fundido) y no al encerrar
            skeleton=Skeleton.load(ChestRig.spec(), self.assets, ChestTuning.HEIGHT),
            sprites=ChestSprites.load(self.assets),
            seed=self.seed,
        )
