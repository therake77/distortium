from __future__ import annotations

import random
from typing import override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_tuning import FrogTuning
from distortium.bosses.frog.well import WellLayer
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.levels.arena import Arena, ArenaBuilder
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer


class FrogArena(Arena[FrogFight]):
    '''La arena del jefe 3 ya armada (el producto de ``FrogArenaBuilder``).

    El fondo del pozo: suelo corrido, el muro invisible de entrada y el pozo (``WellLayer``), que se suma
    al final del fondo (``populate``) y empieza a verse al encerrarse. Al empezar la pelea el pozo se cierra
    a su apertura inicial y después corre la plantilla de ``Arena.start_fight`` (aparece la rana, el HUD
    muestra su barra). No oscurece la sala ni sube un techo propio: el primer plano del piso lo mueve el
    pozo al ensancharse y al abrirse el cielo.
    '''

    frog_spawn_x : float
    well : WellLayer
    skeleton : Skeleton
    sprites : FrogSprites

    def __init__(
            self,
            rect : Rect,
            bounds : ArenaBounds,
            entry_x : float,
            player_spawn : Vector2,
            gate : TileLayer,
            frog_spawn_x : float,
            well : WellLayer,
            skeleton : Skeleton,
            sprites : FrogSprites,
            seed : int | None
        ) -> None:
        super().__init__(rect, bounds, entry_x, player_spawn, gate, gloom=None, ceiling=None, ceiling_lift=0.0, seed=seed)
        self.frog_spawn_x = frog_spawn_x
        self.well = well
        self.skeleton = skeleton
        self.sprites = sprites

    @property
    @override
    def phase_mark(self) -> float:
        return FrogTuning.PHASE_TWO_AT

    @override
    def populate(self, world : World) -> None:
        '''El pozo va al final del fondo (como el ``GloomLayer`` del piso 1): los telones oscurecen los
        bordes de la pantalla pero no tapan el suelo, al jugador ni a la rana.'''
        world.background.layers.append(self.well)

    @override
    def start_fight(self, world : World, player : Player, instant : bool = False) -> FrogFight:
        '''El pozo se ve (con ``instant``, sin animar: al reaparecer en el checkpoint con la pantalla
        cubierta) y después arranca la pelea como en cualquier arena.'''
        self.well.enter_well(instant)
        return super().start_fight(world, player, instant)

    @override
    def create_fight(self, world : World, player : Player) -> FrogFight:
        return FrogFight(world, player, self.bounds, self.frog_spawn_x, self.skeleton, self.sprites, self.well,
                         random.Random(self.seed))


class FrogArenaBuilder(ArenaBuilder[FrogArena]):
    '''Arma la arena del jefe 3 en un origen dado (patrón Builder, ver ``ArenaBuilder``).

    La misma arena sirve al final del piso 3 (``FloorThreeLevel``) y sola, para el desafío
    (``BossThreeArenaLevel``, en x = 0). ``with_ceiling`` le da el primer plano del piso (sin ``lift``): el
    pozo lo sube al ensancharse y al abrirse el cielo.
    '''

    FROG_SPAWN_X : int = 1120

    @override
    def build(self) -> FrogArena:
        sprites = FrogSprites.load(self.assets)
        return FrogArena(
            rect=self._rect(),
            bounds=self._bounds(),
            entry_x=self._entry_x(),
            player_spawn=self._player_spawn(),
            gate=self._gate(),
            frog_spawn_x=self.origin_x + self.FROG_SPAWN_X,
            well=WellLayer(sprites.well_beam, sprites.well_wall, self.ceiling),
            # El esqueleto se carga ahora (con el nivel, bajo el fundido) y no al encerrar: sin tirones
            skeleton=Skeleton.load(FrogRig.spec(), self.assets, FrogTuning.HEIGHT),
            sprites=sprites,
            seed=self.seed,
        )
