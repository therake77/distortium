from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Self

from pygame import Rect, Vector2

from distortium.bosses.boss_fight import BossFight
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.level_events import LevelEvents
from distortium.shared.asset_manager import AssetManager
from distortium.ui.hud import Hud
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.gloom_layer import GloomLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class Arena[F : BossFight](ABC):
    '''La arena de un jefe ya armada (el producto de un ``ArenaBuilder``), en cualquier lugar del mundo.

    El nivel que la contiene la usa en tres momentos:

    1. al armar el suelo: ``ground_layers`` (el muro de entrada, con la colisión apagada, y lo que sume
       cada arena) y, si la arena se oscurece, ``gloom`` al final del fondo;
    2. con el mundo creado: ``populate`` suma lo que la arena tiene desde antes de la pelea;
    3. con el jugador creado: ``encounter`` arma el ``BossEncounter`` que la encierra y llama a
       ``start_fight``.

    ``start_fight`` es un método plantilla (patrón Template Method): crea la pelea (``create_fight``, lo
    propio de cada jefe), le muestra la barra del jefe al HUD del nivel con la marca en ``phase_mark``,
    oscurece la sala y sube el techo. Todas las posiciones ya son absolutas (incluyen el origen).
    '''

    CEILING_LIFT_TIME : float = 1.5

    rect : Rect                     # zona de la arena (de ancho entero y alto del nivel)
    bounds : ArenaBounds            # bordes y suelo para el jefe
    entry_x : float
    player_spawn : Vector2          # dónde aparece (o reaparece) el jugador dentro de la arena
    gate : TileLayer                # muro invisible a la izquierda: se activa al encerrar
    gloom : GloomLayer | None
    ceiling : SlidingLayer | None   # lo que cuelga del techo: sube al encerrar
    ceiling_lift : float
    hud : Hud | None                # el HUD del nivel: al empezar la pelea muestra la barra del jefe
    seed : int | None
    fight : F | None                # la pelea, desde que se encierra al jugador

    def __init__(
            self,
            rect : Rect,
            bounds : ArenaBounds,
            entry_x : float,
            player_spawn : Vector2,
            gate : TileLayer,
            gloom : GloomLayer | None,
            ceiling : SlidingLayer | None,
            ceiling_lift : float,
            seed : int | None
        ) -> None:
        self.rect = Rect(rect)
        self.bounds = bounds
        self.entry_x = entry_x
        self.player_spawn = Vector2(player_spawn)
        self.gate = gate
        self.gloom = gloom
        self.ceiling = ceiling
        self.ceiling_lift = ceiling_lift
        self.hud = None
        self.seed = seed
        self.fight = None

    @property
    def ground_layers(self) -> list[TileLayer]:
        return [self.gate]

    @property
    @abstractmethod
    def phase_mark(self) -> float:
        '''Dónde va la marca de la barra del jefe (la fracción de vida en la que cambia de fase).'''

    def populate(self, world : World) -> None:
        '''Suma al mundo lo que la arena tiene antes de la pelea. Por defecto, nada.'''

    def encounter(self, player : Player, events : LevelEvents, hud : Hud | None = None) -> BossEncounter:
        '''El encuentro que encierra a ``player`` en la arena; ``hud`` muestra la pelea cuando empieza.'''
        self.hud = hud
        return BossEncounter(self.rect, self.entry_x, self.player_spawn, player, [self.gate], self.start_fight, events)

    def start_fight(self, world : World, player : Player, instant : bool = False) -> F:
        '''Arranca la pelea: el jefe aparece, el HUD del jefe se muestra, la sala se oscurece y el techo sube
        (con ``instant``, sin animación: al reaparecer en el checkpoint con la pantalla cubierta).'''
        self.fight = self.create_fight(world, player)
        if self.hud is not None:
            self.hud.show_boss(self.fight, self.phase_mark)
        if self.gloom is not None:
            self.gloom.show(instant)
        if self.ceiling is not None:
            self.ceiling.slide(Vector2(0, -self.ceiling_lift), 0.0 if instant else self.CEILING_LIFT_TIME)
        return self.fight

    @abstractmethod
    def create_fight(self, world : World, player : Player) -> F:
        '''La pelea de este jefe (con su azar de ``seed``).'''


class ArenaBuilder[A : Arena](ABC):
    '''Base de los builders de arenas de jefe (patrón Builder): lo que todas tienen en común.

    Una arena se arma en un origen (``at``: borde izquierdo y suelo) y las medidas de cada una son
    relativas a ese origen; el builder las vuelve absolutas. La misma arena sirve al final de su piso y
    sola, para el modo desafío. Uso: ``XArenaBuilder(assets, vfx).at(x, floor_y).with_height(h)
    .with_seed(s).with_gloom().with_ceiling(techo, lift).build()``.

    Cada arena define su ancho (``COLUMNS``), dónde aparece el jugador (``PLAYER_SPAWN_X``), su mapa
    (``grid``, que el nivel pega al suyo: el suelo es continuo) y ``build``, que usa las ayudas de aquí
    (``_rect``, ``_bounds``, ``_entry_x``, ``_player_spawn``, ``_gate``, ``_gloom``).
    '''

    TILE_SIZE : int = 32
    COLUMNS : int = 48                      # 1536 px: un poco más ancha que la pantalla
    GATE_COLUMNS : int = 2                  # ancho del muro de entrada, en tiles
    GATE_EXTRA_ROWS : int = 20              # cuánto sube el muro por encima del nivel (no se puede saltar)
    ENTRY_DEPTH : int = 96                  # px que hay que meterse en la arena para quedar encerrado
    PLAYER_SPAWN_X : int = 220              # el checkpoint: pasando la entrada, así reaparecer encierra al instante
    DEFAULT_FLOOR_Y : int = 640
    DEFAULT_HEIGHT : int = 736

    assets : AssetManager
    vfx : VfxLibrary                        # los efectos de la arena salen de aquí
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

    def with_ceiling(self, ceiling : SlidingLayer, lift : float = 0.0) -> Self:
        '''Al encerrarse, ``ceiling`` (lo que cuelga del techo) sube ``lift`` px (0: la arena lo mueve a su manera,
        como el pozo de la rana).'''
        self.ceiling = ceiling
        self.ceiling_lift = lift
        return self

    @abstractmethod
    def build(self) -> A:
        pass

    # ------------------------------------------------------------------ ayudas para ``build``

    def _bottom(self) -> int:
        '''Hasta dónde llega la arena hacia abajo (lo que la cámara puede mostrar y el muro de entrada cubre):
        el alto del nivel, salvo que la arena tenga algo más abajo (el vacío de la rana).'''
        return self.height

    def _rect(self) -> Rect:
        return Rect(self.origin_x, 0, self.width(), self._bottom())

    def _bounds(self) -> ArenaBounds:
        return ArenaBounds(self.origin_x, self.origin_x + self.width(), self.floor_y)

    def _entry_x(self) -> float:
        return float(self.origin_x + self.ENTRY_DEPTH)

    def _player_spawn(self) -> Vector2:
        return Vector2(self.origin_x + self.PLAYER_SPAWN_X, self.floor_y - Player.BODY_HEIGHT)

    def _gloom(self) -> GloomLayer | None:
        return GloomLayer(self.assets.load_image(GloomLayer.TOP_IMAGE)) if self.gloomy else None

    def _gate(self) -> TileLayer:
        '''Muro invisible justo a la izquierda de la arena (fuera de lo que muestra la cámara encerrada).
        No se puede deslizar ni saltar desde él. Empieza sin colisión.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = -(-self._bottom() // ts) + self.GATE_EXTRA_ROWS
        grid = ["B" * self.GATE_COLUMNS] * rows
        origin = Vector2(self.origin_x - self.GATE_COLUMNS * ts, -self.GATE_EXTRA_ROWS * ts)
        return TileLayer(grid, {"B": wall}, ts, origin=origin, collidable=False)
