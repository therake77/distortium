import pygame
from pygame import Rect, Surface, Vector2

from distortium.camera.camera import Camera
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.chest_arena_builder import ChestArena, ChestArenaBuilder
from distortium.levels.level_events import LevelEvents
from distortium.levels.professor_appearance import ProfessorAppearance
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
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from distortium.world.ground.strip_layer import StripLayer


class FloorTwoLevel:
    '''Piso 2 del mundo distorsionado: el sótano de los estuches y, al final, la arena simétrica del cofre.

    Armado como el piso 1 (``FloorOneLevel``): el jugador aparece a la izquierda y avanza; el extremo
    derecho del mapa es la arena del jefe 2 (``ChestArenaBuilder``, pegada a la derecha de ``GRID`` con el
    suelo continuo). Al cruzar su entrada queda encerrado (``BossEncounter``): muro invisible detrás, la
    cámara limitada a la arena, checkpoint, la sala se oscurece, la bóveda sube y aparecen el cofre y su
    barra en el HUD. Cuando el cofre se deshace, el nivel emite ``LevelCompleted``.

    El sótano (temp/contexto_gemini.md, sección 7.2): máscaras de silueta generadas con ChatGPT que se tiñen
    con la paleta del piso (``L0``..``L4``); el cielo, la niebla y la oscuridad son los degradados horneados
    de la rama de Diego. Como sus bordes no empalman, las tiras se repiten en espejo (``mirror_x``): la
    simetría es la distorsión del piso. Capas, de atrás hacia adelante:
      cielo (degradado) -> L4 torres de cajas -> niebla del horizonte -> L3 el pasillo y su reflejo
      -> L2 la pared con columnas y puertas -> oscuridad que sube desde el suelo -> suelo (tira de baldosas)
      -> jugador -> L0 tuberías del techo (cuelgan, suben al encerrar).

    Composición para la cámara con zoom: la vista de exploración mide 853x480 px del mundo
    (``Config.CAMERA_ZOOM_EXPLORE``) y la de la arena 1113x626 o más. Por eso las capas del fondo se apoyan
    en el suelo (parallax vertical 1, alturas ``*_RISE`` sobre el borde de arriba del suelo) y no dependen de
    dónde esté la cámara ni de cuánto zoom tenga; el techo (L0) cuelga del borde de arriba de la vista
    (parallax vertical 0); y el suelo se apila hacia abajo hasta donde la cámara puede mostrar
    (``Camera.reach_below``).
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
    FAR : str = "layers/piso2/n2_l4_cajas.png"
    HORIZON_FOG : str = "layers/piso2/niebla_horizonte.png"
    MID : str = "layers/piso2/n2_l3_sotano_espejo.png"
    WALL : str = "layers/piso2/n2_l2_pared.png"
    DARKNESS : str = "layers/piso2/oscuridad_suelo.png"
    NEAR : str = "layers/piso2/n2_l0_tuberias.png"
    GROUND_STRIP : str = "layers/piso2/n2_suelo.png"
    FLOOR_SHEET : str = "tiles/piso2_suelo.png"
    WALL_SHEET : str = "tiles/piso2_muro.png"
    PLANKS_SHEET : str = "tiles/piso2_tablas.png"

    # Paleta del piso 2 (temp/contexto_gemini.md, sección 6): las máscaras se tiñen con ella
    L0 : Color = (0x00, 0x00, 0x00)                 # primer plano y suelo
    L2 : Color = (0x4D, 0x4F, 0x38)
    L3 : Color = (0x7E, 0x76, 0x4C)
    L4 : Color = (0xB3, 0xA0, 0x61)

    # Composición. Alturas en px del mundo; ``*_RISE`` es cuánto sube sobre el borde de arriba del suelo
    FAR_PARALLAX : float = 0.15
    FAR_HEIGHT : int = 160
    FAR_RISE : int = 115            # la base de las cajas (la niebla del horizonte se la come)
    FOG_HEIGHT : int = 98
    FOG_RISE : int = 181            # dónde empieza, arriba, la niebla del horizonte
    MID_PARALLAX : float = 0.40
    MID_HEIGHT : int = 200
    MID_RISE : int = 55             # la base del pasillo y su reflejo
    WALL_PARALLAX : float = 0.70
    WALL_HEIGHT : int = 150
    WALL_SINK : int = 8             # la base de la pared se hunde un poco detrás del suelo
    DARKNESS_HEIGHT : int = 187
    DARKNESS_RISE : int = 140       # dónde empieza, arriba, la oscuridad que sube desde el suelo
    NEAR_PARALLAX : Vector2 = Vector2(1.3, 0.0)     # > 1 en x: pasa más rápido; 0 en y: fijo al techo de la vista
    NEAR_HEIGHT : int = 100         # menor que CEILING_LIFT: al subir en la arena sale de la vista
    GROUND_HEIGHT : int = 80        # alto de una tanda de baldosas; la tira se apila hacia abajo con ellas

    world : World
    player : Player
    hud : Hud                       # vida, resonancia, Armonía, dash y, en la pelea, la barra del jefe
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    arena : ChestArena
    encounter : BossEncounter
    ceiling : SlidingLayer          # L0, las tuberías del techo

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        ts = self.TILE_SIZE
        floor_row = self._floor_row()
        grid = [hall + arena for hall, arena in zip(self.GRID, ChestArenaBuilder.grid(len(self.GRID), floor_row))]
        grid = self.hide_floor(grid, floor_row)
        self.bounds = Rect(0, 0, len(grid[0]) * ts, len(grid) * ts)
        self.ceiling = self.build_ceiling(assets)
        self.arena = (ChestArenaBuilder(assets, self.vfx).at(len(self.GRID[0]) * ts, floor_row * ts)
                      .with_height(self.bounds.height).with_seed(self.ARENA_SEED)
                      .with_gloom().with_ceiling(self.ceiling, self.CEILING_LIFT).build())

        ground = Ground([
            TileLayer(grid, self.tileset(assets), ts),
            *self._barriers(grid),
            *self.arena.ground_layers,
            self.ground_strip(assets, floor_row * ts, self.bounds),
        ])
        background = self.background_layers(assets, self.bounds)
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
    def background_layers(cls, assets : AssetManager, bounds : Rect) -> list[BackgroundLayer]:
        '''El fondo del piso 2, de atrás hacia adelante: degradados y tiras de silueta teñidas, en espejo. Cada
        capa se apoya en el borde de arriba del suelo y solo avanza con su parallax en x. ``bounds`` son los
        límites del nivel: la oscuridad llega hasta donde la cámara puede mostrar por debajo de ellos.'''
        floor_top = cls._floor_row() * cls.TILE_SIZE
        depth = bounds.bottom + Camera.reach_below(bounds) - floor_top      # del suelo al pie de la vista

        def strip(path : str, height : int, parallax : float, base : int, tint : Color) -> ImageLayer:
            '''Tira de silueta de ``height`` px cuya base queda ``base`` px sobre el suelo.'''
            image = cls._scaled(assets.load_image(path), height)
            return ImageLayer(image, parallax=Vector2(parallax, 1.0), offset=Vector2(0, floor_top - base - height),
                              repeat_x=True, repeat_y=False, tint=tint, mirror_x=True)

        def band(path : str, height : int, rise : int, to_bottom : bool = False) -> GradientLayer:
            '''Banda de degradado de ``height`` px que empieza ``rise`` px sobre el suelo; con ``to_bottom`` sigue
            con su último color hasta el pie de la vista.'''
            below = max(0, depth - (height - rise)) if to_bottom else 0
            return GradientLayer(cls._stretched(assets.load_image(path), height, below), top=floor_top - rise, parallax_y=1.0)

        return [
            GradientLayer(assets.load_image(cls.SKY)),
            strip(cls.FAR, cls.FAR_HEIGHT, cls.FAR_PARALLAX, cls.FAR_RISE, cls.L4),
            band(cls.HORIZON_FOG, cls.FOG_HEIGHT, cls.FOG_RISE),
            strip(cls.MID, cls.MID_HEIGHT, cls.MID_PARALLAX, cls.MID_RISE, cls.L3),
            strip(cls.WALL, cls.WALL_HEIGHT, cls.WALL_PARALLAX, -cls.WALL_SINK, cls.L2),
            band(cls.DARKNESS, cls.DARKNESS_HEIGHT, cls.DARKNESS_RISE, to_bottom=True),
        ]

    @classmethod
    def build_ceiling(cls, assets : AssetManager) -> SlidingLayer:
        '''L0: las tuberías y bandejas que cuelgan del techo, negras, delante del jugador. Van pegadas al borde
        de arriba de la vista (parallax vertical 0) y suben al encerrarse en la arena.'''
        near = cls._scaled(assets.load_image(cls.NEAR), cls.NEAR_HEIGHT)
        return SlidingLayer(ImageLayer(near, parallax=cls.NEAR_PARALLAX, offset=Vector2(0, 0),
                                       repeat_x=True, repeat_y=False, tint=cls.L0, mirror_x=True))

    @classmethod
    def ground_strip(cls, assets : AssetManager, top : int, bounds : Rect) -> StripLayer:
        '''El suelo de baldosas: una tira negra desde ``top`` (el borde de arriba del suelo) hasta el pie de lo
        que la cámara puede mostrar de ``bounds``. Los tiles del suelo colisionan pero no se dibujan
        (``hide_floor``).'''
        image = cls._scaled(assets.load_image(cls.GROUND_STRIP), cls.GROUND_HEIGHT)
        return StripLayer(image, top, tint=cls.L0, bottom=bounds.bottom + Camera.reach_below(bounds))

    @classmethod
    def tileset(cls, assets : AssetManager) -> dict[str, Material]:
        '''Suelo, muro y tablones del piso 2 (hojas de autotiling de 4x4 piezas por variante).'''
        ts = cls.TILE_SIZE
        return {
            "#": Material.load_material(assets.load_sheet(cls.FLOOR_SHEET, ts, ts), solid=True),
            "F": Material.invisible(solid=True),
            "C": Material.load_material(assets.load_sheet(cls.WALL_SHEET, ts, ts), solid=True),
            "=": Material.load_material(assets.load_sheet(cls.PLANKS_SHEET, ts, ts), one_way=True),
        }

    # ------------------------------------------------------------------ ayudas

    @staticmethod
    def _scaled(image : Surface, height : int) -> Surface:
        '''Copia a ``height`` px de alto (conserva la proporción), con filtro suave. Se hace una vez al cargar.'''
        width = max(1, round(image.get_width() * height / image.get_height()))
        return pygame.transform.smoothscale(image, (width, height))

    @staticmethod
    def _stretched(column : Surface, height : int, below : int = 0) -> Surface:
        '''Un degradado (columna de 1 px de ancho) estirado a ``height`` px de alto, para que la banda mida lo
        que pide la composición. Con ``below`` suma esas filas debajo repitiendo la última: la banda sigue con su
        color final hasta el pie de lo que la cámara puede mostrar.'''
        stretched = pygame.transform.smoothscale(column, (1, height))
        if below <= 0:
            return stretched
        extended = Surface((1, height + below), pygame.SRCALPHA)
        extended.blit(stretched, (0, 0))
        extended.blit(pygame.transform.scale(stretched.subsurface(Rect(0, height - 1, 1, 1)), (1, below)), (0, height))
        return extended

    @staticmethod
    def hide_floor(grid : list[str], floor_row : int) -> list[str]:
        '''El suelo corrido (desde ``floor_row``) pasa a ``F``: colisiona pero no se dibuja, lo dibuja la
        tira. Los bloques y tablones de arriba siguen siendo tiles.'''
        return [row.replace("#", "F") if y >= floor_row else row for y, row in enumerate(grid)]

    @classmethod
    def _floor_row(cls) -> int:
        '''Primera fila de ``GRID`` que es suelo de lado a lado.'''
        return next(y for y, row in enumerate(cls.GRID) if set(row) == {"#"})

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
