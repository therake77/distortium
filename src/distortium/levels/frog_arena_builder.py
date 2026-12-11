from __future__ import annotations

import random
from typing import override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.frog.broken_moon_backdrop import BrokenMoonBackdrop
from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_tuning import FrogTuning
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.moon_layout import MoonLayout
from distortium.bosses.frog.moon_reflection import MoonReflection
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.levels.arena import Arena, ArenaBuilder
from distortium.world.base import World
from distortium.shared.config import Config
from distortium.world.fall_zone import FallZone
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.ground.ground_layer import TileLayer


class FrogArena(Arena[FrogFight]):
    '''La arena del jefe 3 ya armada (el producto de ``FrogArenaBuilder``).

    Antes de la pelea es el fondo del pozo: agua negra con el reflejo de la luna llena (``MoonReflection``,
    un suelo que se pisa) y el muro invisible de entrada. No hay suelo corrido. Al empezar la pelea
    (``start_fight``) el reflejo se rompe: se quita del suelo, aparecen los pedazos de la luna (``MoonField``,
    las plataformas), se activa el vacío (``FallZone``: caer es la derrota) y el fondo de la luna rota
    (``BrokenMoonBackdrop``) toma la arena con un destello, bajo el temblor de la rotura. Después corre la
    plantilla de ``Arena.start_fight`` (aparece la rana en el trono, el HUD muestra su barra).

    El fondo se suma al del piso en ``populate`` (invisible hasta la rotura) y su capa de luz va al final del HUD
    del mundo, para tapar también la interfaz cuando la luna resplandece al vencer a la rana. ``rect`` llega hasta
    ``VOID_CAMERA_DEPTH`` bajo el agua: la cámara encerrada ve el vacío. Al reaparecer en el checkpoint
    (``instant``) la pelea empieza ya con los pedazos y el fondo, sin destello. No oscurece la sala.
    '''

    frog_spawn_x : float
    field : MoonField
    reflection : MoonReflection
    skeleton : Skeleton
    sprites : FrogSprites
    backdrop : BrokenMoonBackdrop   # el fondo de la luna rota: toma la arena al romperse el reflejo
    void : FallZone | None          # el vacío, desde que empieza la pelea

    def __init__(
            self,
            rect : Rect,
            bounds : ArenaBounds,
            entry_x : float,
            player_spawn : Vector2,
            gate : TileLayer,
            frog_spawn_x : float,
            field : MoonField,
            reflection : MoonReflection,
            skeleton : Skeleton,
            sprites : FrogSprites,
            backdrop : BrokenMoonBackdrop,
            seed : int | None,
            ceiling : SlidingLayer | None = None,
            ceiling_lift : float = 0.0
        ) -> None:
        super().__init__(rect, bounds, entry_x, player_spawn, gate, gloom=None, ceiling=ceiling,
                         ceiling_lift=ceiling_lift, seed=seed)
        self.frog_spawn_x = frog_spawn_x
        self.field = field
        self.reflection = reflection
        self.skeleton = skeleton
        self.sprites = sprites
        self.backdrop = backdrop
        self.void = None

    @property
    @override
    def phase_mark(self) -> float:
        return FrogTuning.PHASE_TWO_AT

    @property
    @override
    def ground_layers(self) -> list[TileLayer]:
        return [self.gate, self.reflection]

    @override
    def populate(self, world : World) -> None:
        '''El fondo de la luna rota va al final de las capas del fondo del piso (encima de ellas, invisible hasta
        la rotura), y su capa de luz al final del HUD del mundo.'''
        world.background.layers.append(self.backdrop)

    @override
    def start_fight(self, world : World, player : Player, instant : bool = False) -> FrogFight:
        '''El reflejo se rompe, salen los pedazos de la luna y el vacío queda activo; arranca la pelea como en
        cualquier arena (así los oyentes de la luna ya escuchan) y entonces el fondo de la luna toma la arena con
        el destello y la sacudida (con ``instant``, sin ellos).'''
        self.break_floor(world)
        self.field.attach(world)
        self.void = FallZone(player, self.field.void_y)
        world.add_system(self.void)
        fight = super().start_fight(world, player, instant)
        if self.backdrop.overlay not in world.hud.layers:
            world.hud.layers.append(self.backdrop.overlay)
        self.backdrop.reveal(instant)
        self.backdrop.shatter(instant)
        return fight

    def break_floor(self, world : World) -> None:
        '''Quita el suelo de agua: desde aquí solo se pisan los pedazos.'''
        self.reflection.collidable = False
        if self.reflection in world.ground.layers:
            world.ground.layers.remove(self.reflection)

    @override
    def create_fight(self, world : World, player : Player) -> FrogFight:
        return FrogFight(world, player, self.bounds, self.frog_spawn_x, self.skeleton, self.sprites, self.field,
                         random.Random(self.seed), self.backdrop, self.void)


class FrogArenaBuilder(ArenaBuilder[FrogArena]):
    '''Arma la arena del jefe 3 en un origen dado (patrón Builder, ver ``ArenaBuilder``).

    La misma arena sirve al final del piso 3 (``FloorThreeLevel``) y sola, para el desafío
    (``BossThreeArenaLevel``, en x = 0). El plano de los pedazos de la luna es ``MoonLayout.standard``; la rana
    se sienta ``FROG_SPAWN_OFFSET`` px a la derecha del centro del trono.

    Diferencias con las otras arenas: ``grid`` no trae suelo (el suelo es el reflejo y luego los pedazos) y
    la arena llega más abajo que el nivel (``_bottom``): el vacío.
    '''

    FROG_SPAWN_OFFSET : int = 150

    @classmethod
    @override
    def grid(cls, rows : int, floor_row : int) -> list[str]:
        '''Sin suelo: lo que se pisa dentro de la arena lo ponen ``MoonReflection`` y los pedazos de la luna.'''
        return ["." * cls.COLUMNS for _ in range(rows)]

    @override
    def _bottom(self) -> int:
        return max(self.height, round(self.floor_y + FrogTuning.VOID_CAMERA_DEPTH))

    @classmethod
    def void_rows(cls) -> int:
        '''Cuántas filas de tiles hacia abajo hay que extender las barreras laterales del nivel (el vacío).'''
        return -(-round(FrogTuning.VOID_CAMERA_DEPTH) // cls.TILE_SIZE)

    def _backdrop_anchor(self) -> Vector2:
        '''El desplazamiento de cámara con el que la arena queda centrada en la pantalla: el fondo de la luna no
        tiene parallax ahí (la cámara encerrada se mueve a su alrededor).'''
        rect = self._rect()
        return Vector2(rect.centerx - Config.W_WIDTH / 2, (rect.height - Config.W_HEIGHT) / 2)

    @override
    def build(self) -> FrogArena:
        sprites = FrogSprites.load(self.assets)
        field = MoonField.build(self.assets, MoonLayout.standard(), self.origin_x, self.floor_y,
                                self.floor_y + FrogTuning.VOID_KILL_DEPTH)
        reflection = MoonReflection.load(self.assets, self.origin_x, self.floor_y, self.width(),
                                         field.throne.center_x - self.origin_x)
        return FrogArena(
            rect=self._rect(),
            bounds=self._bounds(),
            entry_x=self._entry_x(),
            player_spawn=self._player_spawn(),
            gate=self._gate(),
            frog_spawn_x=field.throne.center_x + self.FROG_SPAWN_OFFSET,
            field=field,
            reflection=reflection,
            # El esqueleto se carga ahora (con el nivel, bajo el fundido) y no al encerrar: sin tirones
            skeleton=Skeleton.load(FrogRig.spec(), self.assets, FrogTuning.HEIGHT),
            sprites=sprites,
            backdrop=BrokenMoonBackdrop.load(self.assets, self._backdrop_anchor()),
            seed=self.seed,
            ceiling=self.ceiling,
            ceiling_lift=self.ceiling_lift,
        )
