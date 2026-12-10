from pygame import Rect, Vector2

from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.chest_arena_builder import ChestArena, ChestArenaBuilder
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


class FloorTwoLevel:
    '''Piso 2 del mundo distorsionado: el pasillo de jade y oro y, al final, la arena simétrica del cofre.

    Armado como el piso 1 (``FloorOneLevel``): el jugador aparece a la izquierda y avanza; el extremo
    derecho del mapa es la arena del jefe 2 (``ChestArenaBuilder``, pegada a la derecha de ``GRID`` con el
    suelo continuo). Al cruzar su entrada queda encerrado (``BossEncounter``): muro invisible detrás, la
    cámara limitada a la arena, checkpoint, la sala se oscurece, la bóveda sube y aparecen el cofre y su
    barra en el HUD. Cuando el cofre se deshace, el nivel emite ``LevelCompleted``.

    El arte es el de la rama de Diego horneado a PNG (temp/manifiesto_arte_combate_rapido.md): las capas
    ya traen la paleta del piso, así que se dibujan sin tinte. Capas, de atrás hacia adelante:
      cielo (degradado) -> L4 agujas -> niebla del horizonte -> L3 arcadas -> L2 portales -> oscuridad
      que sube desde el suelo -> suelo (tiles) -> jugador -> L0 bóveda (cuelga del techo, sube al encerrar).

    Las composiciones (alturas, parallax) están pensadas para la ventana de 1280x720.
    '''

    TILE_SIZE : int = 32
    SPAWN : tuple[int, int] = (192, 520)    # esquina de la hitbox del jugador: arranca en el aire y cae

    # El pasillo (la arena se pega a su derecha). # = piso, C = muro, = = tablón one-way, . = vacío
    GRID : list[str] = [
        "..................................................",  # 0
        "..................................................",  # 1
        "..................................................",  # 2
        "..................................................",  # 3
        "..................................................",  # 4
        "..................................................",  # 5
        "..................................................",  # 6
        "..................................................",  # 7
        "..................................................",  # 8
        "..................................................",  # 9
        "..................................................",  # 10
        "..................................................",  # 11
        "..................................................",  # 12
        "..................................................",  # 13
        "......................=====.......................",  # 14
        "..................................................",  # 15
        "..................................................",  # 16
        "..............=====...........=====...............",  # 17
        "......................................###.........",  # 18
        "......................................###.........",  # 19
        "##################################################",  # 20
        "##################################################",  # 21
        "##################################################",  # 22
    ]

    BARRIER_COLUMNS : int = 2       # ancho de cada barrera invisible del borde, en tiles
    BARRIER_EXTRA_ROWS : int = 20   # cuánto sube la barrera por encima del mapa (que no se pueda saltar)
    CEILING_LIFT : int = 160        # px que sube la bóveda al encerrarse en la arena
    ARENA_SEED : int | None = None  # azar de la pelea (fijo: se repite igual, para pruebas)

    # Arte (assets/layers/piso2 y assets/tiles): composición del manifiesto, en pantalla con la cámara arriba
    SKY : str = "layers/piso2/cielo.png"
    FAR : str = "layers/piso2/n2_l4_agujas.png"
    HORIZON_FOG : str = "layers/piso2/niebla_horizonte.png"
    MID : str = "layers/piso2/n2_l3_arcadas.png"
    WALL : str = "layers/piso2/n2_l2_portales.png"
    DARKNESS : str = "layers/piso2/oscuridad_suelo.png"
    NEAR : str = "layers/piso2/n2_l0_boveda.png"
    FLOOR_SHEET : str = "tiles/piso2_suelo.png"
    WALL_SHEET : str = "tiles/piso2_muro.png"
    PLANKS_SHEET : str = "tiles/piso2_tablas.png"

    FAR_PARALLAX : float = 0.15
    FAR_TOP : int = 144
    FOG_TOP : int = 348
    MID_PARALLAX : float = 0.40
    MID_TOP : int = 216
    WALL_PARALLAX : float = 0.70
    WALL_TOP : int = 374
    DARKNESS_PARALLAX : float = 0.60
    DARKNESS_TOP : int = 424
    NEAR_PARALLAX : Vector2 = Vector2(1.3, 1.0)     # > 1 en x: pasa más rápido que el jugador

    world : World
    player : Player
    hud : Hud                       # vida, resonancia, Armonía, dash y, en la pelea, la barra del jefe
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    arena : ChestArena
    encounter : BossEncounter
    ceiling : SlidingLayer          # L0, la bóveda

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        ts = self.TILE_SIZE
        floor_row = self._floor_row()
        grid = [hall + arena for hall, arena in zip(self.GRID, ChestArenaBuilder.grid(len(self.GRID), floor_row))]
        self.bounds = Rect(0, 0, len(grid[0]) * ts, len(grid) * ts)
        self.ceiling = self.build_ceiling(assets)
        self.arena = (ChestArenaBuilder(assets, self.vfx).at(len(self.GRID[0]) * ts, floor_row * ts)
                      .with_height(self.bounds.height).with_seed(self.ARENA_SEED)
                      .with_gloom().with_ceiling(self.ceiling, self.CEILING_LIFT).build())

        ground = Ground([
            TileLayer(grid, self.tileset(assets), ts),
            *self._barriers(grid),
            *self.arena.ground_layers,
        ])
        background = self.background_layers(assets)
        if self.arena.gloom is not None:
            background.append(self.arena.gloom)     # al final del fondo: oscurece todo menos suelo y entidades
        self.world = World(Background(background), ground, foreground=Background([self.ceiling]), vfx=self.vfx)
        self.world.foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 2))
        self.arena.populate(self.world)

        spawn = session.checkpoint if session is not None and session.checkpoint is not None else Vector2(self.SPAWN)
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)
        self.events.watch_player(self.player)
        self.hud = Hud.for_player(self.player, assets)
        self.world.hud.layers.append(self.hud)

        self.encounter = self.arena.encounter(self.player, self.events, self.hud)
        self.world.add_system(self.encounter)

    @property
    def arena_entry_x(self) -> float:
        return self.arena.entry_x

    # ------------------------------------------------------------------ piezas compartidas (la arena sola las usa)

    @classmethod
    def background_layers(cls, assets : AssetManager) -> list[BackgroundLayer]:
        '''El fondo del piso 2, de atrás hacia adelante (sin tinte: la paleta ya está en los PNG).'''
        def strip(path : str, parallax : float, top : int) -> ImageLayer:
            return ImageLayer(assets.load_image(path), parallax=Vector2(parallax, parallax), offset=Vector2(0, top),
                              repeat_x=True, repeat_y=False)

        return [
            GradientLayer(assets.load_image(cls.SKY)),
            strip(cls.FAR, cls.FAR_PARALLAX, cls.FAR_TOP),
            GradientLayer(assets.load_image(cls.HORIZON_FOG), top=cls.FOG_TOP, parallax_y=cls.FAR_PARALLAX),
            strip(cls.MID, cls.MID_PARALLAX, cls.MID_TOP),
            strip(cls.WALL, cls.WALL_PARALLAX, cls.WALL_TOP),
            GradientLayer(assets.load_image(cls.DARKNESS), top=cls.DARKNESS_TOP, parallax_y=cls.DARKNESS_PARALLAX),
        ]

    @classmethod
    def build_ceiling(cls, assets : AssetManager) -> SlidingLayer:
        '''L0: la bóveda que cuelga del techo, delante del jugador. Sube al encerrarse en la arena.'''
        return SlidingLayer(ImageLayer(assets.load_image(cls.NEAR), parallax=cls.NEAR_PARALLAX,
                                       offset=Vector2(0, 0), repeat_x=True, repeat_y=False))

    @classmethod
    def tileset(cls, assets : AssetManager) -> dict[str, Material]:
        '''Suelo, muro y tablones del piso 2 (hojas de autotiling de 4x4 piezas por variante).'''
        ts = cls.TILE_SIZE
        return {
            "#": Material.load_material(assets.load_sheet(cls.FLOOR_SHEET, ts, ts), solid=True),
            "C": Material.load_material(assets.load_sheet(cls.WALL_SHEET, ts, ts), solid=True),
            "=": Material.load_material(assets.load_sheet(cls.PLANKS_SHEET, ts, ts), one_way=True),
        }

    # ------------------------------------------------------------------ ayudas

    def _floor_row(self) -> int:
        '''Primera fila de ``GRID`` que es suelo de lado a lado.'''
        return next(y for y, row in enumerate(self.GRID) if set(row) == {"#"})

    def _barriers(self, grid : list[str]) -> list[TileLayer]:
        '''Barrera invisible a cada lado del mapa, justo fuera de lo que la cámara puede mostrar.'''
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = len(grid) + self.BARRIER_EXTRA_ROWS
        barrier = ["B" * self.BARRIER_COLUMNS] * rows
        top = -self.BARRIER_EXTRA_ROWS * ts
        width = self.BARRIER_COLUMNS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-width, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(len(grid[0]) * ts, top)),
        ]
