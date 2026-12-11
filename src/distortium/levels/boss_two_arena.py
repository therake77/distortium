from pygame import Rect, Vector2

from distortium.bosses.chest.chest_fight import ChestFight
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.chest_arena_builder import ChestArena, ChestArenaBuilder
from distortium.levels.floor_two import FloorTwoLevel as F
from distortium.levels.level_events import LevelEvents
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager
from distortium.ui.hud import Hud
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class BossTwoArenaLevel:
    '''Arena del jefe 2 (买椟还珠, temp/jefes.md) sola, para el modo desafío ("jefe2").

    La misma arena del final del piso 2 (``ChestArenaBuilder``) en x = 0, con el jugador ya adentro: el
    encuentro lo encierra en el primer paso. Usa el fondo, la bóveda y los tiles del piso 2
    (``FloorTwoLevel``): si cambia el arte del piso, la arena lo sigue. Ganar o morir sigue el flujo
    normal (``LevelEvents``). Expone ``world``, ``player``, ``bounds``, ``events``, ``arena``,
    ``encounter`` y ``fight`` (``None`` hasta el primer paso).
    '''

    TILE_SIZE : int = 32
    ROWS : int = 23
    FLOOR_ROW : int = 20                    # el suelo empieza en y = 640
    BARRIER_COLUMNS : int = 2
    BARRIER_EXTRA_ROWS : int = 20
    RANDOM_SEED : int | None = None         # fijo: la pelea se repite igual (pruebas)

    world : World
    player : Player
    hud : Hud
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    arena : ChestArena
    encounter : BossEncounter

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        ts = self.TILE_SIZE
        grid = F.hide_floor(ChestArenaBuilder.grid(self.ROWS, self.FLOOR_ROW), self.FLOOR_ROW)     # el suelo lo dibuja la tira
        self.bounds = Rect(0, 0, len(grid[0]) * ts, self.ROWS * ts)
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        ceiling = F.build_ceiling(assets)
        self.arena = (ChestArenaBuilder(assets, self.vfx).at(0, self.FLOOR_ROW * ts).with_height(self.bounds.height)
                      .with_seed(self.RANDOM_SEED).with_gloom().with_ceiling(ceiling, F.CEILING_LIFT).build())

        ground = Ground([TileLayer(grid, F.tileset(assets), ts), *self._barriers(len(grid[0])), *self.arena.ground_layers,
                         F.ground_strip(assets, self.FLOOR_ROW * ts, self.bounds)])
        background = F.background_layers(assets, self.bounds)
        if self.arena.gloom is not None:
            background.append(self.arena.gloom)
        self.world = World(Background(background), ground, foreground=Background([ceiling]), vfx=self.vfx)
        self.world.foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 2))
        self.arena.populate(self.world)

        spawn = session.checkpoint if session is not None and session.checkpoint is not None else self.arena.player_spawn
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)
        self.events.watch_player(self.player)
        self.hud = Hud.for_player(self.player, assets)
        self.world.hud.layers.append(self.hud)

        self.encounter = self.arena.encounter(self.player, self.events, self.hud)
        self.world.add_system(self.encounter)

    @property
    def fight(self) -> ChestFight | None:
        '''La pelea, desde que el encuentro encierra al jugador (en el primer paso).'''
        return self.arena.fight

    def _barriers(self, columns : int) -> list[TileLayer]:
        '''Barrera invisible a cada lado, justo fuera de lo que la cámara muestra.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        barrier = ["B" * self.BARRIER_COLUMNS] * (self.ROWS + self.BARRIER_EXTRA_ROWS)
        top = -self.BARRIER_EXTRA_ROWS * ts
        width = self.BARRIER_COLUMNS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-width, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(columns * ts, top)),
        ]
