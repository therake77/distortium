import pygame
from pygame import Rect, Vector2

from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.frog_arena_builder import FrogArena, FrogArenaBuilder
from distortium.levels.level_events import LevelEvents
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager
from distortium.ui.hud import Hud
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.base import Background
from distortium.world.background.gradient_layer import GradientLayer
from distortium.world.background.image_layer import ImageLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class FloorThreeLevel:
    '''Piso 3, el pozo: un descenso por salientes hasta el fondo, donde espera la rana (井底之蛙).

    El jugador aparece arriba a la izquierda y baja por tablones y salientes; el extremo derecho del mapa
    es la arena del jefe 3 (``FrogArenaBuilder``, pegada a la derecha de ``GRID``): el fondo del pozo, agua
    negra con el reflejo de la luna que se pisa. Al cruzar su entrada queda encerrado (``BossEncounter``):
    muro invisible detrás, la cámara limitada a la arena (con el vacío debajo), checkpoint, el reflejo se
    rompe en los pedazos de la luna (las plataformas), el fondo de la luna rota toma la arena (en lugar del
    pasillo) y aparecen la rana y su barra. Mientras baja su vida se agrietan pedazos, que caen al vacío; caer es
    la derrota. Al vencerla la luna del fondo resplandece y su luz cubre la pantalla; entonces el nivel emite
    ``LevelCompleted``. Es el último piso: después viene el final del juego.

    Capas (PNG horneados, temp/manifiesto_arte_combate_rapido.md), de atrás hacia adelante:
      cielo (degradado) -> estrellas -> L4 borde del pozo -> niebla del horizonte -> L3 brocal
      -> L2 paredes -> oscuridad que sube desde el suelo -> suelo (tiles) -> jugador y rana
      -> L0 abertura (cuelga del techo) -> partículas del piso.
    En la arena, tras la rotura del reflejo, se suma al final del fondo la luna rota (``BrokenMoonBackdrop``) y
    tapa las capas del pasillo.

    Las barreras invisibles del borde están a la izquierda del todo y a la derecha del todo (al final de
    la arena).
    '''

    TILE_SIZE : int = 32
    SPAWN : tuple[int, int] = (160, 120)    # esquina de la hitbox del jugador: arriba del pozo, cae

    # Mapa del descenso (la arena se pega a su derecha). # = piso (sólido), C = muro (sólido), = = tablón
    # one-way, . = vacío
    GRID : list[str] = [
        "......................................",  # 0
        "......................................",  # 1
        "CC....................................",  # 2
        "CC....................................",  # 3
        "CC....................................",  # 4
        "CC....................................",  # 5
        "CC..#####.............................",  # 6
        "CC....................................",  # 7
        "CC....................................",  # 8
        "CC.........======.....................",  # 9
        "CC....................................",  # 10
        "CC....................................",  # 11
        "CC..................======............",  # 12
        "CC....................................",  # 13
        "CC....................................",  # 14
        "CC.........======.....................",  # 15
        "CC....................................",  # 16
        "CC....................................",  # 17
        "CC..................======............",  # 18
        "CC....................................",  # 19
        "CC....................................",  # 20
        "CC...........................======...",  # 21
        "CC....................................",  # 22
        "CC....................................",  # 23
        "######################################",  # 24
        "######################################",  # 25
        "######################################",  # 26
        "######################################",  # 27
    ]
    BARRIER_COLUMNS : int = 2       # ancho de cada barrera, en tiles
    BARRIER_EXTRA_ROWS : int = 20   # cuánto sube la barrera por encima del mapa, en tiles
    ARENA_SEED : int | None = None  # azar de la pelea (fijo: se repite igual, para pruebas)

    # Arte (PNG con la paleta del piso ya horneada: se dibujan sin teñir)
    SKY : str = "layers/piso3/cielo.png"                        # degradado 1x720
    STARS : str = "layers/piso3/n3_estrellas.png"
    FAR : str = "layers/piso3/n3_l4_borde.png"
    HORIZON_FOG : str = "layers/piso3/niebla_horizonte.png"     # degradado 1x158
    MID : str = "layers/piso3/n3_l3_brocal.png"
    WALL : str = "layers/piso3/n3_l2_paredes.png"
    DARKNESS : str = "layers/piso3/oscuridad_suelo.png"         # degradado 1x288
    NEAR : str = "layers/piso3/n3_l0_abertura.png"
    FLOOR_SHEET : str = "tiles/piso3_suelo.png"                 # hojas de autotiling: 4x4 piezas por variante
    WALL_SHEET : str = "tiles/piso3_muro.png"
    PLANKS_SHEET : str = "tiles/piso3_tablas.png"

    # Composición (coordenadas de pantalla con la cámara en y = 0; ver el manifiesto)
    STARS_PARALLAX : float = 0.04
    FAR_PARALLAX : float = 0.15
    FAR_TOP : int = 144
    HORIZON_FOG_TOP : int = 348
    MID_PARALLAX : float = 0.40
    MID_TOP : int = 216
    WALL_PARALLAX : float = 0.70
    WALL_TOP : int = 374
    DARKNESS_TOP : int = 424
    DARKNESS_PARALLAX : float = 0.60
    # L0 cuelga del borde de arriba de la vista (parallax vertical 0) y es bajo: con el zoom de la cámara nunca
    # llega a la altura del profesor, ni siquiera arriba del todo del descenso, donde aparece.
    NEAR_PARALLAX : Vector2 = Vector2(1.3, 0.0)     # > 1 en x: pasa más rápido que el jugador
    NEAR_HEIGHT : int = 100                         # alto de la abertura, en px de la vista
    NEAR_LIFT : int = 140                           # px que sube al empezar la pelea: deja ver el fondo de la luna

    world : World
    player : Player
    hud : Hud                       # vida, resonancia, Armonía, dash y, en la pelea, la barra del jefe
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    arena : FrogArena
    encounter : BossEncounter
    near : SlidingLayer             # L0, la abertura que cuelga del techo (sube al empezar la pelea)

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        ts = self.TILE_SIZE
        grid = self._grid()
        self.bounds = Rect(0, 0, len(grid[0]) * ts, len(grid) * ts)
        self.near = self.build_near(assets)
        self.arena = (FrogArenaBuilder(assets, self.vfx).at(len(self.GRID[0]) * ts, self._floor_row() * ts)
                      .with_height(self.bounds.height).with_seed(self.ARENA_SEED)
                      .with_ceiling(self.near, self.NEAR_LIFT).build())

        layers = [TileLayer(grid, self.tileset(assets), ts), *self._barriers(grid), *self.arena.ground_layers]
        self.world = World(Background(self.build_background(assets)), Ground(layers),
                           foreground=Background([self.near]), vfx=self.vfx)
        self.arena.populate(self.world)
        self.world.foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 3))

        spawn = session.checkpoint if session is not None and session.checkpoint is not None else Vector2(self.SPAWN)
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)
        self.events.watch_player(self.player)
        self.hud = Hud.for_player(self.player, assets)
        self.world.hud.layers.append(self.hud)

        self.encounter = self.arena.encounter(self.player, self.events, self.hud)
        self.world.add_system(self.encounter)

    # ------------------------------------------------------------------ escenografía (la reusa la arena sola)

    @classmethod
    def build_background(cls, assets : AssetManager) -> list[BackgroundLayer]:
        '''El fondo del pozo, de atrás hacia adelante (ver el docstring de la clase).'''
        def strip(name : str, parallax : float, top : int) -> ImageLayer:
            return ImageLayer(assets.load_image(name), parallax=Vector2(parallax, parallax), offset=Vector2(0, top),
                              repeat_x=True, repeat_y=False)

        return [
            GradientLayer(assets.load_image(cls.SKY)),
            strip(cls.STARS, cls.STARS_PARALLAX, 0),
            strip(cls.FAR, cls.FAR_PARALLAX, cls.FAR_TOP),
            GradientLayer(assets.load_image(cls.HORIZON_FOG), top=cls.HORIZON_FOG_TOP, parallax_y=cls.FAR_PARALLAX),
            strip(cls.MID, cls.MID_PARALLAX, cls.MID_TOP),
            strip(cls.WALL, cls.WALL_PARALLAX, cls.WALL_TOP),
            GradientLayer(assets.load_image(cls.DARKNESS), top=cls.DARKNESS_TOP, parallax_y=cls.DARKNESS_PARALLAX),
        ]

    @classmethod
    def build_near(cls, assets : AssetManager) -> SlidingLayer:
        '''L0: la abertura del pozo, en negro delante del jugador, colgando del borde de arriba de la vista. Es
        del descenso: al empezar la pelea la arena la sube (``with_ceiling``) y queda el fondo de la luna.'''
        image = assets.load_image(cls.NEAR)
        width = max(1, round(image.get_width() * cls.NEAR_HEIGHT / image.get_height()))
        image = pygame.transform.smoothscale(image, (width, cls.NEAR_HEIGHT))
        return SlidingLayer(ImageLayer(image, parallax=cls.NEAR_PARALLAX, offset=Vector2(0, 0), repeat_x=True,
                                       repeat_y=False))

    @classmethod
    def tileset(cls, assets : AssetManager) -> dict[str, Material]:
        ts = cls.TILE_SIZE
        return {
            "#": Material.load_material(assets.load_sheet(cls.FLOOR_SHEET, ts, ts), solid=True),
            "C": Material.load_material(assets.load_sheet(cls.WALL_SHEET, ts, ts), solid=True),
            "=": Material.load_material(assets.load_sheet(cls.PLANKS_SHEET, ts, ts), one_way=True),
        }

    # ------------------------------------------------------------------ suelo

    def _grid(self) -> list[str]:
        '''El mapa entero: ``GRID`` (el descenso) con la arena pegada a su derecha (mismo suelo).'''
        arena = FrogArenaBuilder.grid(len(self.GRID), self._floor_row())
        return [left + right for left, right in zip(self.GRID, arena)]

    def _floor_row(self) -> int:
        '''Primera fila de ``GRID`` que es suelo de lado a lado.'''
        return next(y for y, row in enumerate(self.GRID) if set(row) == {"#"})

    def _barriers(self, grid : list[str]) -> list[TileLayer]:
        '''Barrera invisible a cada lado del mapa, justo fuera de lo que la cámara puede mostrar.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        barrier = ["B" * self.BARRIER_COLUMNS] * (len(grid) + self.BARRIER_EXTRA_ROWS + FrogArenaBuilder.void_rows())
        top = -self.BARRIER_EXTRA_ROWS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-self.BARRIER_COLUMNS * ts, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(len(grid[0]) * ts, top)),
        ]
