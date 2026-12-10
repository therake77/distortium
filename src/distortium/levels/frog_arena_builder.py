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
from distortium.levels.arena import ArenaBuilder
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.level_events import LevelEvents
from distortium.ui.hud import Hud
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer


class FrogArena:
    '''La arena del jefe 3 ya armada (el producto de ``FrogArenaBuilder``; cumple el protocolo ``Arena``).

    El fondo del pozo: suelo corrido, el muro invisible de entrada y el pozo (``WellLayer``), que se suma
    al primer plano del nivel (``populate``) y empieza a verse al encerrarse. Al empezar la pelea
    (``start_fight``) aparece la rana, el HUD muestra su barra y el pozo se cierra a su apertura inicial.
    '''

    rect : Rect
    bounds : ArenaBounds
    entry_x : float
    player_spawn : Vector2
    frog_spawn_x : float
    gate : TileLayer                # muro invisible a la izquierda: se activa al encerrar
    well : WellLayer
    skeleton : Skeleton
    sprites : FrogSprites
    seed : int | None
    hud : Hud | None                # el HUD del nivel: al empezar la pelea muestra la barra del jefe
    fight : FrogFight | None        # la pelea, desde que se encierra al jugador

    def __init__(
            self,
            rect : Rect,
            bounds : ArenaBounds,
            entry_x : float,
            player_spawn : Vector2,
            frog_spawn_x : float,
            gate : TileLayer,
            well : WellLayer,
            skeleton : Skeleton,
            sprites : FrogSprites,
            seed : int | None
        ) -> None:
        self.rect = Rect(rect)
        self.bounds = bounds
        self.entry_x = entry_x
        self.player_spawn = Vector2(player_spawn)
        self.frog_spawn_x = frog_spawn_x
        self.gate = gate
        self.well = well
        self.skeleton = skeleton
        self.sprites = sprites
        self.seed = seed
        self.hud = None
        self.fight = None

    @property
    def ground_layers(self) -> list[TileLayer]:
        return [self.gate]

    def populate(self, world : World) -> None:
        '''El pozo va al final del fondo (como el ``GloomLayer`` del piso 1): los telones oscurecen los
        bordes de la pantalla pero no tapan el suelo, al jugador ni a la rana.'''
        world.background.layers.append(self.well)

    def encounter(self, player : Player, events : LevelEvents, hud : Hud | None = None) -> BossEncounter:
        '''El encuentro que encierra a ``player`` en la arena; ``hud`` muestra la pelea cuando empieza.'''
        self.hud = hud
        return BossEncounter(self.rect, self.entry_x, self.player_spawn, player, [self.gate], self.start_fight, events)

    def start_fight(self, world : World, player : Player, instant : bool = False) -> FrogFight:
        '''Arranca la pelea: el pozo se ve (con ``instant``, sin animar: al reaparecer en el checkpoint con
        la pantalla cubierta), aparece la rana y el HUD muestra su barra.'''
        self.well.enter_well(instant)
        self.fight = FrogFight(world, player, self.bounds, self.frog_spawn_x, self.skeleton, self.sprites, self.well,
                               random.Random(self.seed))
        if self.hud is not None:
            self.hud.show_boss(self.fight, FrogTuning.PHASE_TWO_AT)
        return self.fight


class FrogArenaBuilder(ArenaBuilder[FrogArena]):
    '''Arma la arena del jefe 3 en un origen dado (patrón Builder, ver ``ArenaBuilder``).

    La misma arena sirve al final del piso 3 (``FloorThreeLevel``) y sola, para el desafío
    (``BossThreeArenaLevel``, en x = 0). ``with_ceiling`` le da el primer plano del piso: el pozo lo sube
    al ensancharse y al abrirse el cielo.
    '''

    FROG_SPAWN_X : int = 1120

    @override
    def build(self) -> FrogArena:
        sprites = FrogSprites.load(self.assets)
        return FrogArena(
            rect=self.rect(),
            bounds=self.bounds(),
            entry_x=self.entry_x(),
            player_spawn=self.player_spawn(),
            frog_spawn_x=self.origin_x + self.FROG_SPAWN_X,
            gate=self.gate(),
            well=WellLayer(sprites.well_beam, sprites.well_wall, self.ceiling),
            # El esqueleto se carga ahora (con el nivel, bajo el fundido) y no al encerrar: sin tirones
            skeleton=Skeleton.load(FrogRig.spec(), self.assets, FrogTuning.HEIGHT),
            sprites=sprites,
            seed=self.seed,
        )
