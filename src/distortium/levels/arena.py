from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Protocol, Self

from pygame import Rect, Vector2

from distortium.bosses.boss_fight import BossFight
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.level_events import LevelEvents
from distortium.shared.asset_manager import AssetManager
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material

if TYPE_CHECKING:
    from distortium.ui.hud import Hud


class Arena(Protocol):
    '''La arena de un jefe ya armada, en cualquier lugar del mundo (el producto de un ``ArenaBuilder``).

    El nivel que la contiene la usa en tres momentos:

    1. al armar el suelo: ``ground_layers`` (el muro de entrada y lo que la arena suma al suelo, con la
       colisión apagada hasta encerrar);
    2. con el mundo creado: ``populate`` suma lo que la arena pone en el mundo (entidades, capas);
    3. con el jugador creado: ``encounter`` arma el ``BossEncounter`` que la encierra y llama a
       ``start_fight`` (crea la pelea y le muestra el jefe al HUD del nivel).

    Todas las posiciones ya son absolutas (incluyen el origen de la arena).
    '''

    rect : Rect                     # zona de la arena (de ancho entero y alto del nivel)
    bounds : ArenaBounds            # bordes y suelo para el jefe
    entry_x : float                 # línea que el jugador cruza para quedar encerrado
    player_spawn : Vector2          # dónde aparece (o reaparece) el jugador dentro de la arena

    @property
    def ground_layers(self) -> list[TileLayer]: ...

    def populate(self, world : World) -> None: ...

    def encounter(self, player : Player, events : LevelEvents, hud : Hud | None = None) -> BossEncounter: ...

    def start_fight(self, world : World, player : Player, instant : bool = False) -> BossFight: ...


class ArenaBuilder[A](ABC):
    '''Base de los builders de arenas de jefe (patrón Builder con Template Method).

    Reúne lo común a todas las arenas: dónde va (``at``: borde izquierdo y suelo), el alto del nivel, la
    semilla del azar de la pelea, el primer plano que se corre al encerrar (``with_ceiling``), el ancho
    (``COLUMNS`` tiles), el mapa de suelo corrido (``grid``) y el muro invisible de entrada (``gate``).
    Cada jefe define su producto en ``build`` con estas piezas.

    Uso: ``FrogArenaBuilder(assets, vfx).at(origin_x, floor_y).with_height(h).with_seed(s).build()``.
    El suelo de la arena lo pone el nivel (ver ``grid``): así es continuo con el resto del piso.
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
    vfx : VfxLibrary
    origin_x : int
    floor_y : int
    height : int                            # alto del nivel (la arena va de y = 0 a height)
    seed : int | None
    ceiling : SlidingLayer | None
    ceiling_lift : float

    def __init__(self, assets : AssetManager, vfx : VfxLibrary) -> None:
        self.assets = assets
        self.vfx = vfx
        self.origin_x = 0
        self.floor_y = self.DEFAULT_FLOOR_Y
        self.height = self.DEFAULT_HEIGHT
        self.seed = None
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

    def with_ceiling(self, ceiling : SlidingLayer, lift : float = 0.0) -> Self:
        '''El primer plano que cuelga del techo: la arena lo corre (al encerrar, o el pozo al abrirse).'''
        self.ceiling = ceiling
        self.ceiling_lift = lift
        return self

    @abstractmethod
    def build(self) -> A:
        '''Arma la arena con las piezas comunes (``rect``, ``bounds``, ``entry_x``, ``player_spawn``,
        ``gate``) más las del jefe.'''

    # ------------------------------------------------------------------ piezas comunes

    def rect(self) -> Rect:
        return Rect(self.origin_x, 0, self.width(), self.height)

    def bounds(self) -> ArenaBounds:
        return ArenaBounds(self.origin_x, self.origin_x + self.width(), self.floor_y)

    def entry_x(self) -> float:
        return self.origin_x + self.ENTRY_DEPTH

    def player_spawn(self) -> Vector2:
        return Vector2(self.origin_x + self.PLAYER_SPAWN_X, self.floor_y - Player.BODY_HEIGHT)

    def gate(self) -> TileLayer:
        '''Muro invisible justo a la izquierda de la arena (fuera de lo que muestra la cámara encerrada).
        No se puede deslizar ni saltar desde él. Empieza sin colisión.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = -(-self.height // ts) + self.GATE_EXTRA_ROWS
        grid = ["B" * self.GATE_COLUMNS] * rows
        origin = Vector2(self.origin_x - self.GATE_COLUMNS * ts, -self.GATE_EXTRA_ROWS * ts)
        return TileLayer(grid, {"B": wall}, ts, origin=origin, collidable=False)
