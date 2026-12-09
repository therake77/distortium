from pygame import Rect, Surface, Vector2

from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.shared.asset_manager import AssetManager
from distortium.shared.graphics import Graphic
from distortium.shared.sprite_cutter import SpriteCutter
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.base import Background
from distortium.world.background.image_layer import ImageLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class HallwayLevel:
    '''Escena de prueba: el pasillo de la facultad (piso 1: blanco, ceniza y acento rojo).

    Arma un ``World`` con la pared de ladrillo como fondo, el piso y las plataformas como suelo
    y al jugador. Expone ``world``, ``player`` y ``bounds`` (tamaño del nivel en píxeles).

    Arte: todo sale de ``assets/``. Los tilesets descargados (CC0, ver assets/CREDITS.md) se
    recortan al cargar; el resto son PNG propios (pared, tiles, props y el profesor provisional).
    '''

    TILE_SIZE : int = 32
    FLOOR_ROW : int = 18                # primera fila del piso: el suelo empieza en y = 18 * 32 = 576
    SPAWN : tuple[int, int] = (192, 256)    # esquina de la hitbox del jugador: arranca en el aire y cae
    PROP_SCALE : int = 2                # los sprites descargados son de 16x16: se amplían x2

    # Mapa del suelo. C = concreto (sólido), # = piso de ladrillo (sólido), = = tablón one-way, . = vacío
    GRID : list[str] = [
        "CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC",  # 0
        "CC....................................................CCCC....................CC",  # 1
        "CC....................................................CCCC....................CC",  # 2
        "CC....................................................CCCC....................CC",  # 3
        "CC....................................................CCCC....................CC",  # 4
        "CC....................................................CCCC....................CC",  # 5
        "CC....................................................CCCC....................CC",  # 6
        "CC....................................................CCCC....................CC",  # 7
        "CC....................................................CCCC....................CC",  # 8
        "CC................................=====...............CCCC....................CC",  # 9
        "CC....................................................CCCC....................CC",  # 10
        "CC....................................................CCCC....................CC",  # 11
        "CC..........................====.........====.........CCCC....................CC",  # 12
        "CC....................................................CCCC..........CCCCC.....CC",  # 13
        "CC................................................................CCCCCCC.....CC",  # 14
        "CC..............CC...=====.....................====.............CCCCCCCCC.....CC",  # 15
        "CC..........CC..CC............................................CCCCCCCCCCC.====CC",  # 16
        "CC..........CC..CC............................................CCCCCCCCCCC.....CC",  # 17
        "################################################################################",  # 18
        "################################################################################",  # 19
    ]

    # Recortes (x, y, ancho, alto, en píxeles del PNG original) de los sprites CC0 que se usan
    SCHOOL_SHEET : str = "props/inside_school_tileset.png"
    OFFICE_SHEET : str = "props/office_space_tileset.png"
    SCHOOL_LOCKERS : tuple[int, int, int, int] = (16, 6, 64, 26)
    SCHOOL_DOOR : tuple[int, int, int, int] = (22, 32, 18, 32)
    OFFICE_DOOR : tuple[int, int, int, int] = (83, 5, 26, 42)
    OFFICE_PAINTING : tuple[int, int, int, int] = (144, 4, 32, 24)
    OFFICE_WINDOW : tuple[int, int, int, int] = (176, 4, 48, 36)
    OFFICE_CABINETS : tuple[int, int, int, int] = (400, 26, 32, 21)
    OFFICE_COOLER : tuple[int, int, int, int] = (99, 67, 11, 28)
    OFFICE_WALL_GREY : tuple[int, int, int] = (148, 148, 148)    # fondo liso de esa hoja, se vuelve transparente

    # Arte propio del nivel
    WALL_IMAGE : str = "backgrounds/hallway_wall.png"
    FLOOR_SHEET : str = "tiles/hallway_floor.png"           # hojas de autotiling: 4x4 piezas por variante
    CONCRETE_SHEET : str = "tiles/hallway_concrete.png"
    PLANKS_SHEET : str = "tiles/hallway_planks.png"
    PROPS_DIR : str = "props/hallway/"
    LIGHT_TUBE : str = PROPS_DIR + "fluorescent_tube.png"
    LIGHT_GLOW : str = PROPS_DIR + "light_glow.png"

    # Jugador: una fila por estado en la hoja -> (fila, cantidad de frames, fps)
    PLAYER_SHEET : str = "sprites/professor.png"
    PLAYER_FRAME : tuple[int, int] = (48, 60)
    PLAYER_ANIMATIONS : dict[str, tuple[int, int, float]] = {
        "idle": (0, 2, 2.0),
        "run": (1, 4, 9.0),
        "jump": (2, 1, 0.0),
        "fall": (3, 1, 0.0),
    }

    world : World
    player : Player
    bounds : Rect

    def __init__(self, assets : AssetManager, input_state : InputState) -> None:
        self.bounds = Rect(0, 0, len(self.GRID[0]) * self.TILE_SIZE, len(self.GRID) * self.TILE_SIZE)

        ground = Ground([TileLayer(list(self.GRID), self._build_tileset(assets), self.TILE_SIZE)])
        background = Background(self._build_background(assets))
        self.world = World(background, ground)

        self.player = Player(Vector2(self.SPAWN), self._player_graphics(assets), input_state)
        self.world.add(self.player)

    # ------------------------------------------------------------------ jugador

    def _player_graphics(self, assets : AssetManager) -> dict[str, Graphic]:
        '''Un ``Graphic`` por estado, a partir de la hoja del profesor.'''
        width, height = self.PLAYER_FRAME
        sheet = assets.load_sheet(self.PLAYER_SHEET, width, height)
        return {
            state: Graphic.from_frames(sheet[row][:count], fps)
            for state, (row, count, fps) in self.PLAYER_ANIMATIONS.items()
        }

    # ------------------------------------------------------------------ suelo

    def _build_tileset(self, assets : AssetManager) -> dict[str, Material]:
        '''Un Material por carácter del mapa, cada uno con su hoja de autotiling.'''
        ts = self.TILE_SIZE
        return {
            "#": Material.load_material(assets.load_sheet(self.FLOOR_SHEET, ts, ts), solid=True),
            "C": Material.load_material(assets.load_sheet(self.CONCRETE_SHEET, ts, ts), solid=True),
            "=": Material.load_material(assets.load_sheet(self.PLANKS_SHEET, ts, ts), one_way=True),
        }

    # ------------------------------------------------------------------ fondo

    def _build_background(self, assets : AssetManager) -> list[BackgroundLayer]:
        '''Capas de atrás hacia adelante: pared, objetos de la pared, luces.

        Todo se mueve con la cámara (parallax 1): es la pared que está justo detrás del jugador.
        '''
        floor_y = self.FLOOR_ROW * self.TILE_SIZE
        wall = assets.load_image(self.WALL_IMAGE)
        layers : list[BackgroundLayer] = [
            ImageLayer(wall, parallax=Vector2(1, 1), repeat_x=True, repeat_y=False)
        ]
        layers += self._wall_props(assets, floor_y)
        layers += self._lights(assets)
        return layers

    def _wall_props(self, assets : AssetManager, floor_y : int) -> list[BackgroundLayer]:
        scale = self.PROP_SCALE
        school = assets.load_image(self.SCHOOL_SHEET)
        office = assets.load_image(self.OFFICE_SHEET)
        grey = self.OFFICE_WALL_GREY

        lockers = SpriteCutter.cut(school, Rect(self.SCHOOL_LOCKERS), scale)
        school_door = SpriteCutter.cut(school, Rect(self.SCHOOL_DOOR), scale)
        office_door = SpriteCutter.cut(office, Rect(self.OFFICE_DOOR), scale)
        painting = SpriteCutter.cut(office, Rect(self.OFFICE_PAINTING), scale)
        window = SpriteCutter.cut(office, Rect(self.OFFICE_WINDOW), scale)
        cabinets = SpriteCutter.cut(office, Rect(self.OFFICE_CABINETS), scale, key=grey)
        cooler = SpriteCutter.cut(office, Rect(self.OFFICE_COOLER), scale)

        # (imagen, x, borde inferior). Los objetos de piso apoyan en floor_y; el resto cuelga de la pared
        placements : list[tuple[Surface, int, int]] = [
            (self._prop(assets, "galaxy_poster"), 100, 476),
            (self._prop(assets, "grille_door"), 250, floor_y),
            (self._prop(assets, "display_case_0"), 600, 470),
            (lockers, 900, floor_y),
            (office_door, 1060, floor_y),
            (self._prop(assets, "exit_sign"), 1066, floor_y - office_door.get_height() - 8),
            (cabinets, 1170, floor_y),
            (painting, 1262, 470),
            (window, 1450, 430),
            (self._prop(assets, "display_case_1"), 1570, 470),
            (self._prop(assets, "fire_extinguisher"), 1700, floor_y - 40),
            (cooler, 1780, floor_y),
            (school_door, 1850, floor_y),
            (self._prop(assets, "grille_door"), 1915, floor_y),
            (self._prop(assets, "galaxy_poster"), 2180, 380),
            (lockers, 2372, floor_y),
        ]
        return [self._layer(image, x, bottom - image.get_height()) for image, x, bottom in placements]

    def _lights(self, assets : AssetManager) -> list[BackgroundLayer]:
        '''Tubos fluorescentes bajo el techo, con su halo frío.'''
        tube = assets.load_image(self.LIGHT_TUBE)
        glow = assets.load_image(self.LIGHT_GLOW)
        ceiling = self.TILE_SIZE
        xs = range(160, self.bounds.width, 320)
        glows = [self._layer(glow, x - glow.get_width() // 2, ceiling) for x in xs]
        tubes = [self._layer(tube, x - tube.get_width() // 2, ceiling) for x in xs]
        return glows + tubes

    def _prop(self, assets : AssetManager, name : str) -> Surface:
        '''Un prop propio del pasillo, por nombre de archivo (sin extensión).'''
        return assets.load_image(self.PROPS_DIR + name + ".png")

    @staticmethod
    def _layer(image : Surface, x : int, y : int) -> ImageLayer:
        '''Capa con una sola imagen fija en el mundo, con su esquina superior izquierda en (x, y).'''
        return ImageLayer(
            image,
            parallax=Vector2(1, 1),
            offset=Vector2(x, y),
            repeat_x=False,
            repeat_y=False
        )
