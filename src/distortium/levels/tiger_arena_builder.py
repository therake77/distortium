from __future__ import annotations

import random
from typing import override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.bosses.tiger.pillar import Pillar, PillarSprite
from distortium.bosses.tiger.tiger_fight import TigerFight
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_tuning import TigerTuning
from distortium.bosses.tiger.whisperer_rig import WhispererRig
from distortium.entities.player import Player
from distortium.levels.arena import Arena, ArenaBuilder
from distortium.render.renderer import Color
from distortium.world.background.gloom_layer import GloomLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer


class TigerArena(Arena[TigerFight]):
    '''La arena del jefe 1 ya armada (el producto de ``TigerArenaBuilder``), en cualquier lugar del mundo.

    Además de lo común (``Arena``): los salientes de los pilares en ``ground_layers`` (con la colisión
    apagada), y ``populate`` suma las marcas del suelo y los pilares (todavía bajo tierra). La pelea es
    ``TigerFight``, con la marca de la barra en ``PHASE_TWO_AT``.
    '''

    tiger_spawn_x : float
    pillars : list[Pillar]
    marks : list[FloorMark]
    tiger_skeleton : Skeleton
    figure_skeleton : Skeleton

    def __init__(
            self,
            rect : Rect,
            bounds : ArenaBounds,
            entry_x : float,
            player_spawn : Vector2,
            tiger_spawn_x : float,
            pillars : list[Pillar],
            marks : list[FloorMark],
            gate : TileLayer,
            gloom : GloomLayer | None,
            ceiling : SlidingLayer | None,
            ceiling_lift : float,
            tiger_skeleton : Skeleton,
            figure_skeleton : Skeleton,
            seed : int | None
        ) -> None:
        super().__init__(rect, bounds, entry_x, player_spawn, gate, gloom, ceiling, ceiling_lift, seed)
        self.tiger_spawn_x = tiger_spawn_x
        self.pillars = pillars
        self.marks = marks
        self.tiger_skeleton = tiger_skeleton
        self.figure_skeleton = figure_skeleton

    @property
    @override
    def ground_layers(self) -> list[TileLayer]:
        return [self.gate, *(pillar.layer for pillar in self.pillars)]

    @property
    @override
    def phase_mark(self) -> float:
        return TigerTuning.PHASE_TWO_AT

    @override
    def populate(self, world : World) -> None:
        '''Suma las marcas del suelo (la pista de la fase 1) y los pilares (todavía bajo tierra).'''
        for entity in (*self.marks, *self.pillars):
            world.add(entity)

    @override
    def create_fight(self, world : World, player : Player) -> TigerFight:
        return TigerFight(
            world, player, self.bounds, self.tiger_spawn_x, self.tiger_skeleton, self.figure_skeleton,
            self.pillars, self.marks, random.Random(self.seed),
        )


class TigerArenaBuilder(ArenaBuilder[TigerArena]):
    '''Arma la arena del jefe 1 en un origen dado (patrón Builder, sobre ``ArenaBuilder``).

    La misma arena sirve al final del piso 1 (``FloorOneLevel``, a la derecha del pasillo) y sola,
    para el desafío (``BossOneArenaLevel``, en x = 0). Las medidas son relativas al borde izquierdo de
    la arena (``origin_x``) y al suelo (``floor_y``); el builder las vuelve absolutas.

    Uso: ``TigerArenaBuilder(assets, vfx).at(origin_x, floor_y).with_height(h).with_seed(s).with_gloom().build()``
    (``with_gloom`` y ``with_ceiling`` son para cuando la arena comparte el fondo y el techo del piso).
    El suelo de la arena lo pone el nivel (ver ``grid``): así es continuo con el resto del piso.
    '''

    TIGER_SPAWN_X : int = 1180
    PILLAR_XS : tuple[int, int, int] = (338, 768, 1198)     # centros de los pilares (y de las marcas)
    PILLAR_HEIGHT : int = 340
    PILLAR_TINT : Color = (30, 26, 34)      # casi negro como el suelo, apenas levantado para que el profesor (negro) se lea encima

    @override
    def build(self) -> TigerArena:
        x0, floor_y = self.origin_x, self.floor_y
        sprite = PillarSprite(self.assets, self.PILLAR_HEIGHT)
        pillars = [Pillar(sprite, x0 + x, floor_y, self.PILLAR_TINT) for x in self.PILLAR_XS]
        marks = [FloorMark(self.vfx, x0 + x, floor_y) for x in self.PILLAR_XS]
        return TigerArena(
            rect=self._rect(),
            bounds=self._bounds(),
            entry_x=self._entry_x(),
            player_spawn=self._player_spawn(),
            tiger_spawn_x=x0 + self.TIGER_SPAWN_X,
            pillars=pillars,
            marks=marks,
            gate=self._gate(),
            gloom=self._gloom(),
            ceiling=self.ceiling,
            ceiling_lift=self.ceiling_lift,
            # Los esqueletos se cargan ahora (con el nivel, bajo el fundido) y no al encerrar: sin tirones
            tiger_skeleton=Skeleton.load(TigerRig.spec(), self.assets, TigerTuning.HEIGHT),
            figure_skeleton=Skeleton.load(WhispererRig.spec(), self.assets, TigerTuning.FIGURE_REST_HEIGHT),
            seed=self.seed,
        )
