from pygame import Rect, Vector2

from distortium.bosses.frog.frog_fight import FrogFight
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.floor_three import FloorThreeLevel as F
from distortium.levels.frog_arena_builder import FrogArena, FrogArenaBuilder
from distortium.levels.level_events import LevelEvents
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager
from distortium.ui.hud import Hud
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class BossThreeArenaLevel:
    '''Arena del jefe 3 (井底之蛙) sola: la pelea con la rana sin bajar por el pozo (el desafío "rana").

    En el juego la arena está al fondo del piso 3 (``FloorThreeLevel``); esta escena ("jefe3") la arma con
    el mismo ``FrogArenaBuilder`` en x = 0, con el jugador ya adentro: el encuentro lo encierra en el
    primer paso. Reutiliza la escenografía del piso 3 (fondo, primer plano, baldosas). Ganar o morir sigue
    el flujo normal (``LevelEvents``).

    Expone ``world``, ``player``, ``bounds``, ``events``, ``arena``, ``encounter`` y ``fight`` (``None``
    hasta el primer paso).
    '''

    TILE_SIZE : int = 32
    COLUMNS : int = FrogArenaBuilder.COLUMNS
    ROWS : int = 23
    FLOOR_ROW : int = 20                    # el agua (y luego los pedazos de la luna) está en y = 640
    BARRIER_COLUMNS : int = 2
    BARRIER_EXTRA_ROWS : int = 20
    RANDOM_SEED : int | None = None         # fijo: la pelea se repite igual (pruebas)

    world : World
    player : Player
    hud : Hud
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    arena : FrogArena
    encounter : BossEncounter
    near : SlidingLayer

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        ts = self.TILE_SIZE
        self.bounds = Rect(0, 0, self.COLUMNS * ts, self.ROWS * ts)
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        self.near = F.build_near(assets)
        self.arena = (FrogArenaBuilder(assets, self.vfx).at(0, self.FLOOR_ROW * ts).with_height(self.bounds.height)
                      .with_seed(self.RANDOM_SEED).with_ceiling(self.near, F.NEAR_LIFT).build())

        grid = FrogArenaBuilder.grid(self.ROWS, self.FLOOR_ROW)
        layers = [TileLayer(grid, F.tileset(assets), ts), *self._barriers(), *self.arena.ground_layers]
        self.world = World(Background(F.build_background(assets)), Ground(layers),
                           foreground=Background([self.near]), vfx=self.vfx)
        self.arena.populate(self.world)
        self.arena.backdrop.reveal(instant=True)        # sin pasillo que cruzar: la luna rota está desde el principio
        self.world.foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 3))

        spawn = session.checkpoint if session is not None and session.checkpoint is not None else self.arena.player_spawn
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)
        self.events.watch_player(self.player)
        self.hud = Hud.for_player(self.player, assets)
        self.world.hud.layers.append(self.hud)

        self.encounter = self.arena.encounter(self.player, self.events, self.hud)
        self.world.add_system(self.encounter)

    @property
    def fight(self) -> FrogFight | None:
        '''La pelea, desde que el encuentro encierra al jugador (en el primer paso).'''
        return self.arena.fight

    def _barriers(self) -> list[TileLayer]:
        '''Barrera invisible a cada lado, justo fuera de lo que la cámara muestra.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        barrier = ["B" * self.BARRIER_COLUMNS] * (self.ROWS + self.BARRIER_EXTRA_ROWS + FrogArenaBuilder.void_rows())
        top = -self.BARRIER_EXTRA_ROWS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-self.BARRIER_COLUMNS * ts, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(self.COLUMNS * ts, top)),
        ]
