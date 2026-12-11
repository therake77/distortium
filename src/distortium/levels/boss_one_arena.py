import pygame
from pygame import Rect, Surface, Vector2

from distortium.bosses.tiger.tiger_fight import TigerFight
from distortium.camera.camera import Camera
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.floor_one import FloorOneLevel as F
from distortium.levels.level_events import LevelEvents
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.levels.tiger_arena_builder import TigerArena, TigerArenaBuilder
from distortium.render.renderer import Color
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager
from distortium.ui.hud import Hud
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.base import Background
from distortium.world.background.gradient_layer import GradientLayer
from distortium.world.background.image_layer import ImageLayer
from distortium.world.background.gloom_layer import GloomLayer
from distortium.world.background.presence_layer import PresenceLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from distortium.world.ground.strip_layer import StripLayer


class BossOneArenaLevel:
    '''Arena del jefe 1 (三人成虎, temp/jefes.md) sola, para probar la pelea: una sala amplia y oscura.

    En el juego la arena está al final del piso 1 (``FloorOneLevel``); esta escena ("jefe1") la arma
    con el mismo ``TigerArenaBuilder`` en x = 0, con el jugador ya adentro: el encuentro lo encierra en
    el primer paso. Ganar o morir sigue el flujo normal (``LevelEvents``).

    Reutiliza las capas de ``FloorOneLevel`` (cielo en degradado, casilleros L4, niebla, tigres de la
    niebla, pasillo en ola L3, muro L2, oscuridad, suelo en tira, primer plano L0) con la paleta más
    oscura y una banda negra arriba, para que se sienta cerrada. Las rutas de arte salen de
    ``FloorOneLevel``: si cambia el arte del piso, la arena lo sigue.

    Contenido: suelo corrido con barreras invisibles a los lados y la arena del builder (marcas, pilares,
    muro de entrada y, al encerrar, la pelea y el HUD provisional). Expone ``world``, ``player``,
    ``bounds``, ``events``, ``arena``, ``encounter`` y ``fight`` (``None`` hasta el primer paso).
    '''

    TILE_SIZE : int = 32
    COLUMNS : int = TigerArenaBuilder.COLUMNS
    ROWS : int = 23
    FLOOR_ROW : int = 20                    # el suelo empieza en y = 640
    BARRIER_COLUMNS : int = 2
    BARRIER_EXTRA_ROWS : int = 20
    RANDOM_SEED : int | None = None         # fijo: la pelea se repite igual (pruebas)

    # Paleta: la del piso 1, oscurecida
    DARKEN : float = 0.5
    # Degradados (columnas de 1 px, ver GradientLayer) de la paleta oscurecida; el techo es el mismo de ``GloomLayer``
    SKY_GRADIENT : str = "layers/piso1/jefe_cielo.png"
    HORIZON_FOG : str = "layers/piso1/jefe_niebla_horizonte.png"
    DARKNESS_GRADIENT : str = "layers/piso1/jefe_oscuridad_suelo.png"

    # Composición en pantalla (con la cámara arriba de todo)
    HORIZON_Y : int = 410
    FAR_HEIGHT : int = 250
    MID_HEIGHT : int = 300
    MID_TOP : int = 250
    WALL_HEIGHT : int = 230
    WALL_SINK : int = 12
    NEAR_HEIGHT : int = 150
    NEAR_TOP : int = -40
    TIGER_PLACEMENTS : list[tuple[int, int, bool]] = [(2, 180, False), (5, 760, True), (3, 1130, False)]

    world : World
    player : Player
    hud : Hud                       # vida, resonancia, Armonía, dash y, en la pelea, la barra del jefe
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    arena : TigerArena
    encounter : BossEncounter

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        ts = self.TILE_SIZE
        self.bounds = Rect(0, 0, self.COLUMNS * ts, self.ROWS * ts)
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        floor_y = self.FLOOR_ROW * ts
        self.arena = (TigerArenaBuilder(assets, self.vfx).at(0, floor_y).with_height(self.bounds.height)
                      .with_seed(self.RANDOM_SEED).build())

        layers : list[TileLayer | StripLayer] = [self._floor_layer(), *self._barriers(), *self.arena.ground_layers]
        layers.append(self._ground_strip(assets, floor_y))
        self.world = World(Background(self._background(assets, floor_y)), Ground(layers),
                           foreground=Background(self._foreground(assets)), vfx=self.vfx)
        self.world.foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 1))   # copos y niebla del piso 1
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
    def fight(self) -> TigerFight | None:
        '''La pelea, desde que el encuentro encierra al jugador (en el primer paso).'''
        return self.arena.fight

    # ------------------------------------------------------------------ suelo

    def _floor_layer(self) -> TileLayer:
        '''Suelo corrido: colisiona pero no se dibuja (lo dibuja la tira).'''
        ts = self.TILE_SIZE
        grid = ["." * self.COLUMNS if y < self.FLOOR_ROW else "#" * self.COLUMNS for y in range(self.ROWS)]
        floor = Material.invisible(solid=True)
        return TileLayer(grid, {"#": floor}, ts)

    def _barriers(self) -> list[TileLayer]:
        '''Barrera invisible a cada lado, justo fuera de lo que la cámara muestra (como en el piso 1).'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = self.ROWS + self.BARRIER_EXTRA_ROWS
        barrier = ["B" * self.BARRIER_COLUMNS] * rows
        top = -self.BARRIER_EXTRA_ROWS * ts
        width = self.BARRIER_COLUMNS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-width, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(self.COLUMNS * ts, top)),
        ]

    def _ground_strip(self, assets : AssetManager, floor_y : int) -> StripLayer:
        assert F.GROUND_STRIP is not None
        image = self._scaled(assets.load_image(F.GROUND_STRIP), self.bounds.height - floor_y)
        return StripLayer(image, floor_y, tint=F.GROUND_TINT, bottom=self.bounds.bottom + Camera.reach_below(self.bounds))

    # ------------------------------------------------------------------ fondo

    def _background(self, assets : AssetManager, floor_y : int) -> list[BackgroundLayer]:
        dark = self._dark
        horizon = self.HORIZON_Y
        far = self._scaled(assets.load_image(F.FAR_STRIP), self.FAR_HEIGHT)
        mid = self._scaled(assets.load_image(F.MID_STRIP), self.MID_HEIGHT)
        wall = self._scaled(assets.load_image(F.WALL_STRIP), self.WALL_HEIGHT)
        layers : list[BackgroundLayer] = [
            GradientLayer(assets.load_image(self.SKY_GRADIENT)),
            ImageLayer(far, parallax=Vector2(F.FAR_PARALLAX, F.FAR_PARALLAX), offset=Vector2(0, horizon - self.FAR_HEIGHT),
                       repeat_x=True, repeat_y=False, tint=dark(F.L4)),
            GradientLayer(assets.load_image(self.HORIZON_FOG), top=horizon - 90, parallax_y=F.FAR_PARALLAX),
        ]
        for number, x, flip in self.TIGER_PLACEMENTS:
            image = self._scaled(assets.load_image(F.TIGERS.format(number)), F.TIGER_HEIGHT)
            position = Vector2(x, horizon - image.get_height() + 6)
            layers.append(PresenceLayer(image, position, Vector2(F.PRESENCE_PARALLAX, F.PRESENCE_PARALLAX),
                                        tint=dark(F.TIGER_TINT), flip_x=flip))
        layers += [
            ImageLayer(mid, parallax=Vector2(F.MID_PARALLAX, F.MID_PARALLAX), offset=Vector2(0, self.MID_TOP),
                       repeat_x=True, repeat_y=False, tint=dark(F.L3)),
            ImageLayer(wall, parallax=Vector2(F.WALL_PARALLAX, F.WALL_PARALLAX),
                       offset=Vector2(0, floor_y + self.WALL_SINK - self.WALL_HEIGHT),
                       repeat_x=True, repeat_y=False, tint=dark(F.L2)),
            GradientLayer(assets.load_image(self.DARKNESS_GRADIENT), top=horizon - 10, parallax_y=F.DARKNESS_PARALLAX),
            # Techo cerrado: oscuridad que baja desde arriba
            GradientLayer(assets.load_image(GloomLayer.TOP_IMAGE)),
        ]
        return layers

    def _foreground(self, assets : AssetManager) -> list[BackgroundLayer]:
        '''L0 recortado: lo que cuelga del techo no baja hasta la cima de los pilares.'''
        near = self._scaled(assets.load_image(F.NEAR_STRIP), self.NEAR_HEIGHT)
        return [ImageLayer(near, parallax=F.NEAR_PARALLAX, offset=Vector2(0, self.NEAR_TOP),
                           repeat_x=True, repeat_y=False, tint=F.BLACK)]

    # ------------------------------------------------------------------ ayudas

    @classmethod
    def _dark(cls, color : Color, factor : float | None = None) -> Color:
        '''``color`` oscurecido por ``DARKEN`` (o ``factor``); conserva el alfa si lo trae.'''
        k = cls.DARKEN if factor is None else factor
        rgb = (round(color[0] * k), round(color[1] * k), round(color[2] * k))
        return (*rgb, color[3]) if len(color) == 4 else rgb

    @staticmethod
    def _scaled(image : Surface, height : int) -> Surface:
        width = max(1, round(image.get_width() * height / image.get_height()))
        return pygame.transform.smoothscale(image, (width, height))
