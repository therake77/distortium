from __future__ import annotations

import random
from typing import Self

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
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.level_events import LevelEvents
from distortium.render.renderer import Color
from distortium.shared.asset_manager import AssetManager
from distortium.ui.hud import Hud
from distortium.ui.hud_sprites import HudSprites
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.gloom_layer import GloomLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class TigerArena:
    '''La arena del jefe 1 ya armada (el producto de ``TigerArenaBuilder``), en cualquier lugar del mundo.

    El nivel que la contiene la usa en tres momentos:

    1. al armar el suelo: ``ground_layers`` (el muro de entrada y los salientes de los pilares, con la
       colisión apagada) y, si la arena se oscurece, ``gloom`` al final del fondo;
    2. con el mundo creado: ``populate`` suma las marcas del suelo y los pilares;
    3. con el jugador creado: ``encounter`` arma el ``BossEncounter`` que la encierra y llama a
       ``start_fight`` (crea ``TigerFight``, suma el HUD del jefe, oscurece la sala y sube el techo).

    Todas las posiciones ya son absolutas (incluyen el origen de la arena).
    '''

    CEILING_LIFT_TIME : float = 1.5

    rect : Rect                     # zona de la arena (de ancho entero y alto del nivel)
    bounds : ArenaBounds            # bordes y suelo para el tigre
    entry_x : float
    player_spawn : Vector2          # dónde aparece (o reaparece) el jugador dentro de la arena
    tiger_spawn_x : float
    pillars : list[Pillar]
    marks : list[FloorMark]
    gate : TileLayer                # muro invisible a la izquierda: se activa al encerrar
    gloom : GloomLayer | None
    ceiling : SlidingLayer | None   # lo que cuelga del techo: sube al encerrar para no tapar los pilares
    ceiling_lift : float
    tiger_skeleton : Skeleton
    figure_skeleton : Skeleton
    hud_sprites : HudSprites        # las imágenes del HUD del jefe, ya cargadas
    seed : int | None
    fight : TigerFight | None       # la pelea, desde que se encierra al jugador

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
            hud_sprites : HudSprites,
            seed : int | None
        ) -> None:
        self.rect = Rect(rect)
        self.bounds = bounds
        self.entry_x = entry_x
        self.player_spawn = Vector2(player_spawn)
        self.tiger_spawn_x = tiger_spawn_x
        self.pillars = pillars
        self.marks = marks
        self.gate = gate
        self.gloom = gloom
        self.ceiling = ceiling
        self.ceiling_lift = ceiling_lift
        self.tiger_skeleton = tiger_skeleton
        self.figure_skeleton = figure_skeleton
        self.hud_sprites = hud_sprites
        self.seed = seed
        self.fight = None

    @property
    def ground_layers(self) -> list[TileLayer]:
        return [self.gate, *(pillar.layer for pillar in self.pillars)]

    def populate(self, world : World) -> None:
        '''Suma las marcas del suelo (la pista de la fase 1) y los pilares (todavía bajo tierra).'''
        for entity in (*self.marks, *self.pillars):
            world.add(entity)

    def encounter(self, player : Player, events : LevelEvents) -> BossEncounter:
        return BossEncounter(self.rect, self.entry_x, self.player_spawn, player, [self.gate], self.start_fight, events)

    def start_fight(self, world : World, player : Player, instant : bool = False) -> TigerFight:
        '''Arranca la pelea: el tigre aparece, el HUD del jefe se muestra, la sala se oscurece y el techo sube
        (con ``instant``, sin animación: al reaparecer en el checkpoint con la pantalla cubierta).'''
        self.fight = TigerFight(
            world, player, self.bounds, self.tiger_spawn_x, self.tiger_skeleton, self.figure_skeleton,
            self.pillars, self.marks, random.Random(self.seed),
        )
        assert player.health is not None
        attached = False
        for layer in world.hud.layers:
            if isinstance(layer, Hud):
                layer.boss = self.fight
                layer.threshold = TigerTuning.PHASE_TWO_AT
                layer.resonance = player.controller.resonance
                attached = True
                break
        if not attached:
            world.hud.layers.append(
                Hud(
                    player.health,
                    self.hud_sprites,
                    self.fight,
                    TigerTuning.PHASE_TWO_AT,
                    resonance=player.controller.resonance,
                    combat=player,
                )
            )
        if self.gloom is not None:
            self.gloom.show(instant)
        if self.ceiling is not None:
            self.ceiling.slide(Vector2(0, -self.ceiling_lift), 0.0 if instant else self.CEILING_LIFT_TIME)
        return self.fight


class TigerArenaBuilder:
    '''Arma la arena del jefe 1 en un origen dado (patrón Builder).

    La misma arena sirve al final del piso 1 (``FloorOneLevel``, a la derecha del pasillo) y sola,
    para pruebas (``BossOneArenaLevel``, en x = 0). Las medidas son relativas al borde izquierdo de
    la arena (``origin_x``) y al suelo (``floor_y``); el builder las vuelve absolutas.

    Uso: ``TigerArenaBuilder(assets, vfx).at(origin_x, floor_y).with_height(h).with_seed(s).with_gloom().build()``
    (``with_gloom`` y ``with_ceiling`` son para cuando la arena comparte el fondo y el techo del piso).
    El suelo de la arena lo pone el nivel (ver ``grid``): así es continuo con el resto del piso.
    '''

    TILE_SIZE : int = 32
    COLUMNS : int = 48                      # 1536 px: un poco más ancha que la pantalla
    GATE_COLUMNS : int = 2                  # ancho del muro de entrada, en tiles
    GATE_EXTRA_ROWS : int = 20              # cuánto sube el muro por encima del nivel (no se puede saltar)
    ENTRY_DEPTH : int = 96                  # px que hay que meterse en la arena para quedar encerrado
    PLAYER_SPAWN_X : int = 220              # el checkpoint: pasando la entrada, así reaparecer encierra al instante
    TIGER_SPAWN_X : int = 1180
    PILLAR_XS : tuple[int, int, int] = (338, 768, 1198)     # centros de los pilares (y de las marcas)
    PILLAR_HEIGHT : int = 500
    PILLAR_TINT : Color = (30, 26, 34)      # casi negro como el suelo, apenas levantado para que el profesor (negro) se lea encima
    DEFAULT_FLOOR_Y : int = 640
    DEFAULT_HEIGHT : int = 736

    assets : AssetManager
    vfx : VfxLibrary                        # los efectos de la arena (marcas del suelo) salen de aquí
    origin_x : int
    floor_y : int
    height : int                            # alto del nivel (la arena va de y = 0 a height)
    seed : int | None
    gloomy : bool
    ceiling : SlidingLayer | None
    ceiling_lift : float

    def __init__(self, assets : AssetManager, vfx : VfxLibrary) -> None:
        self.assets = assets
        self.vfx = vfx
        self.origin_x = 0
        self.floor_y = self.DEFAULT_FLOOR_Y
        self.height = self.DEFAULT_HEIGHT
        self.seed = None
        self.gloomy = False
        self.ceiling = None
        self.ceiling_lift = 0.0

    @classmethod
    def width(cls) -> int:
        return cls.COLUMNS * cls.TILE_SIZE

    @classmethod
    def grid(cls, rows : int, floor_row : int) -> list[str]:
        '''El mapa de la arena: suelo corrido (``#``) desde ``floor_row``. Se pega a la derecha del mapa del piso.'''
        return ["." * cls.COLUMNS if y < floor_row else "#" * cls.COLUMNS for y in range(rows)]

    # ------------------------------------------------------------------ pasos

    def at(self, origin_x : int, floor_y : int) -> Self:
        self.origin_x = origin_x
        self.floor_y = floor_y
        return self

    def with_height(self, height : int) -> Self:
        self.height = height
        return self

    def with_seed(self, seed : int | None) -> Self:
        '''Semilla del azar de la pelea (``None``: distinta cada vez; fija: se repite igual, para pruebas).'''
        self.seed = seed
        return self

    def with_gloom(self, gloomy : bool = True) -> Self:
        '''La sala se oscurece al encerrarse (``GloomLayer``): para cuando el fondo es el del piso, sin oscurecer.'''
        self.gloomy = gloomy
        return self

    def with_ceiling(self, ceiling : SlidingLayer, lift : float) -> Self:
        '''Al encerrarse, ``ceiling`` (lo que cuelga del techo) sube ``lift`` px y deja ver la cima de los pilares.'''
        self.ceiling = ceiling
        self.ceiling_lift = lift
        return self

    def build(self) -> TigerArena:
        x0, floor_y = self.origin_x, self.floor_y
        sprite = PillarSprite(self.assets, self.PILLAR_HEIGHT)
        pillars = [Pillar(sprite, x0 + x, floor_y, self.PILLAR_TINT) for x in self.PILLAR_XS]
        marks = [FloorMark(self.vfx, x0 + x, floor_y) for x in self.PILLAR_XS]
        return TigerArena(
            rect=Rect(x0, 0, self.width(), self.height),
            bounds=ArenaBounds(x0, x0 + self.width(), floor_y),
            entry_x=x0 + self.ENTRY_DEPTH,
            player_spawn=Vector2(x0 + self.PLAYER_SPAWN_X, floor_y - Player.BODY_HEIGHT),
            tiger_spawn_x=x0 + self.TIGER_SPAWN_X,
            pillars=pillars,
            marks=marks,
            gate=self._gate(),
            gloom=GloomLayer(self.assets.load_image(GloomLayer.TOP_IMAGE)) if self.gloomy else None,
            ceiling=self.ceiling,
            ceiling_lift=self.ceiling_lift,
            # Los esqueletos se cargan ahora (con el nivel, bajo el fundido) y no al encerrar: sin tirones
            tiger_skeleton=Skeleton.load(TigerRig.spec(), self.assets, TigerTuning.HEIGHT),
            figure_skeleton=Skeleton.load(WhispererRig.spec(), self.assets, TigerTuning.FIGURE_REST_HEIGHT),
            hud_sprites=HudSprites.load(self.assets),
            seed=self.seed,
        )

    def _gate(self) -> TileLayer:
        '''Muro invisible justo a la izquierda de la arena (fuera de lo que muestra la cámara encerrada).
        No se puede deslizar ni saltar desde él. Empieza sin colisión.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = -(-self.height // ts) + self.GATE_EXTRA_ROWS
        grid = ["B" * self.GATE_COLUMNS] * rows
        origin = Vector2(self.origin_x - self.GATE_COLUMNS * ts, -self.GATE_EXTRA_ROWS * ts)
        return TileLayer(grid, {"B": wall}, ts, origin=origin, collidable=False)
