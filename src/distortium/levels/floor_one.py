import pygame
from pygame import Rect, Surface, Vector2

from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.render.renderer import Color
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.base import Background
from distortium.world.background.gradient_layer import GradientLayer
from distortium.world.background.image_layer import ImageLayer
from distortium.world.background.presence_layer import PresenceLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from distortium.world.ground.strip_layer import StripLayer


class FloorOneLevel:
    '''Escena de prueba del piso 1 en el mundo distorsionado: el pasillo que se repite.

    Prueba la dirección de arte de temp/contexto_gemini.md: capas de silueta teñidas con la paleta
    del piso, niebla entre capas, negro como estructura y tigres que solo se ven de lejos.

    Capas, de atrás hacia adelante:
      cielo (degradado) -> L4 casilleros gigantes -> niebla del horizonte -> tigres (presencias)
      -> L3 pasillo en ola -> oscuridad que sube desde el suelo -> suelo L1 (tiles teñidos)
      -> jugador -> L0 primer plano negro (cuelga del techo, tapa al jugador).

    Pendiente: L2 (muro cercano) y la viñeta todavía no existen.
    Las posiciones verticales están pensadas para la ventana actual de 800x600.
    '''

    TILE_SIZE : int = 32
    SPAWN : tuple[int, int] = (192, 400)    # esquina de la hitbox del jugador: arranca en el aire y cae

    # Mapa del suelo. # = piso (sólido), C = muro (sólido), = = tablón one-way, . = vacío
    GRID : list[str] = [
        "................................................................................",  # 0
        "................................................................................",  # 1
        "................................................................................",  # 2
        "................................................................................",  # 3
        "................................................................................",  # 4
        "................................................................................",  # 5
        "................................................................................",  # 6
        "................................................................................",  # 7
        "CC............................................................................CC",  # 8
        "CC............................................................................CC",  # 9
        "CC..................................====......................................CC",  # 10
        "CC............................................................................CC",  # 11
        "CC.............................====........====.........................====..CC",  # 12
        "CC............................................................................CC",  # 13
        "CC.........................====...................====...............====.....CC",  # 14
        "CC............................................................................CC",  # 15
        "CC..............##.....====...........................====.......####.........CC",  # 16
        "CC.............###...........................................######...........CC",  # 17
        "################################################################################",  # 18
        "################################################################################",  # 19
    ]

    # Paleta del piso 1 (temp/contexto_gemini.md, sección 6)
    BLACK : Color = (0, 0, 0)
    SHADOW : Color = (0x2A, 0x24, 0x30)     # L1 / sombra
    L2 : Color = (0x54, 0x4E, 0x55)
    L3 : Color = (0x80, 0x7A, 0x7B)
    L4 : Color = (0xAF, 0xA9, 0xA4)
    FOG : Color = (0xE8, 0xE2, 0xD6)        # niebla / horizonte
    SKY : Color = (0x6E, 0x68, 0x78)        # cielo arriba
    # La oscuridad que sube desde abajo termina en SHADOW: un suelo del mismo tono se funde con ella y
    # no se ve su borde superior. Más oscuro, el suelo se lee como la capa más cercana.
    GROUND_TINT : Color = BLACK

    # Composición (coordenadas de pantalla con la cámara en y = 0)
    HORIZON_Y : int = 390
    FAR_HEIGHT : int = 260                  # alto en pantalla de la tira de casilleros (L4)
    MID_HEIGHT : int = 320                  # alto en pantalla de la tira del pasillo en ola (L3)
    MID_TOP : int = 200
    FAR_PARALLAX : float = 0.15
    PRESENCE_PARALLAX : float = 0.25
    MID_PARALLAX : float = 0.4
    DARKNESS_PARALLAX : float = 0.6
    WALL_HEIGHT : int = 240                 # alto en pantalla de la tira del muro cercano (L2)
    WALL_SINK : int = 12                    # cuánto se hunde la base del muro detrás del suelo
    WALL_PARALLAX : float = 0.7
    NEAR_HEIGHT : int = 240                 # alto en pantalla de la tira del primer plano (L0)
    NEAR_PARALLAX : Vector2 = Vector2(1.3, 1.0)     # > 1 en x: pasa más rápido que el jugador

    # Arte
    FAR_STRIP : str = "layers/piso1/n1_l4_horizonte.png"
    MID_STRIP : str = "layers/piso1/n1_l3_edificio.png"
    WALL_STRIP : str = "layers/piso1/n1_l2_pared.png"
    NEAR_STRIP : str = "layers/piso1/n1_l0_primer_plano.png"
    TIGERS : str = "sprites/tigres_niebla/tigre_niebla_{}.png"
    TIGER_HEIGHT : int = 64
    TIGER_TINT : Color = (0x80, 0x7A, 0x7B, 190)
    # (número de tigre, x en el espacio de su capa, espejado). El rango visible de esa capa es
    # 0 .. ancho de pantalla + (ancho del nivel - ancho de pantalla) * PRESENCE_PARALLAX
    TIGER_PLACEMENTS : list[tuple[int, int, bool]] = [
        (1, 120, False),
        (4, 430, False),
        (2, 690, True),
        (5, 960, False),
        (3, 1180, True),
    ]
    # Suelo: una tira de imagen repetida (None: se dibujan los tiles de FLOOR_SHEET). Para probar otro
    # suelo basta cambiar el archivo; la colisión sale siempre de GRID.
    GROUND_STRIP : str | None = "layers/piso1/n1_suelo.png"
    PLATFORMS : bool = False        # False: solo suelo. True: también las plataformas y bloques de GRID
    EDGE_WALLS : bool = False       # False: los bordes son una barrera invisible fuera de la pantalla. True: los muros C de GRID
    BARRIER_COLUMNS : int = 2       # ancho de cada barrera, en tiles
    BARRIER_EXTRA_ROWS : int = 20   # cuánto sube la barrera por encima del mapa, en tiles (que no se pueda saltar por encima)
    FLOOR_SHEET : str = "tiles/hallway_floor.png"           # hojas de autotiling: 4x4 piezas por variante
    WALL_SHEET : str = "tiles/hallway_concrete.png"
    PLANKS_SHEET : str = "tiles/hallway_planks.png"

    world : World
    player : Player
    bounds : Rect

    def __init__(self, assets : AssetManager, input_state : InputState) -> None:
        grid = self._grid()
        self.bounds = Rect(0, 0, len(grid[0]) * self.TILE_SIZE, len(grid) * self.TILE_SIZE)

        # El suelo es la capa L1: los tiles se tiñen con el tono sombra y quedan como una masa oscura
        layers : list[TileLayer | StripLayer] = [
            TileLayer(grid, self._build_tileset(assets), self.TILE_SIZE, tint=self.SHADOW),
            *self._build_barriers(grid)
        ]
        strip = self._build_ground_strip(assets)
        if strip is not None:
            layers.append(strip)
        ground = Ground(layers)
        self.world = World(Background(self._build_background(assets)), ground,
                           foreground=Background(self._build_foreground(assets)))

        self.player = Player(Vector2(self.SPAWN), ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)

    # ------------------------------------------------------------------ suelo

    def _grid(self) -> list[str]:
        '''``GRID`` sin lo que las opciones apagan: los muros ``C`` de los bordes (``EDGE_WALLS``) y las
        plataformas y bloques sueltos sobre el suelo corrido (``PLATFORMS``).'''
        grid = list(self.GRID)
        if not self.EDGE_WALLS:
            grid = [row.replace("C", ".") for row in grid]
        if not self.PLATFORMS:
            floor = self._floor_row()
            grid = [row.replace("=", ".").replace("#", ".") if y < floor else row for y, row in enumerate(grid)]
        return grid

    def _build_barriers(self, grid : list[str]) -> list[TileLayer]:
        '''Barrera invisible a cada lado del mapa, justo fuera de lo que la cámara puede mostrar (la cámara
        se detiene en los bordes del nivel). Frena al jugador sin que se vea ninguna pared, y no se puede
        deslizar ni saltar desde ella.'''
        if self.EDGE_WALLS:
            return []
        ts = self.TILE_SIZE
        wall = Material.load_single(Surface((ts, ts), pygame.SRCALPHA), solid=True, visible=False, grippable=False)
        rows = len(grid) + self.BARRIER_EXTRA_ROWS
        barrier = ["B" * self.BARRIER_COLUMNS] * rows
        top = -self.BARRIER_EXTRA_ROWS * ts
        width = self.BARRIER_COLUMNS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-width, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(len(grid[0]) * ts, top)),
        ]

    def _floor_row(self) -> int:
        '''Primera fila de ``GRID`` que es suelo de lado a lado.'''
        return next(y for y, row in enumerate(self.GRID) if set(row) == {"#"})

    def _build_ground_strip(self, assets : AssetManager) -> StripLayer | None:
        '''La tira que dibuja el suelo, desde el borde superior de los tiles sólidos hasta el pie de la pantalla.'''
        if self.GROUND_STRIP is None:
            return None
        top = self._floor_row() * self.TILE_SIZE
        image = self._scaled(assets.load_image(self.GROUND_STRIP), Config.W_HEIGHT - top)
        return StripLayer(image, top, tint=self.GROUND_TINT)

    def _build_tileset(self, assets : AssetManager) -> dict[str, Material]:
        ts = self.TILE_SIZE
        if self.GROUND_STRIP is None:
            floor = Material.load_material(assets.load_sheet(self.FLOOR_SHEET, ts, ts), solid=True)
        else:
            # Colisiona pero no se dibuja: el suelo lo dibuja la tira
            floor = Material.load_single(Surface((ts, ts), pygame.SRCALPHA), solid=True, visible=False)
        return {
            "#": floor,
            "C": Material.load_material(assets.load_sheet(self.WALL_SHEET, ts, ts), solid=True),
            "=": Material.load_material(assets.load_sheet(self.PLANKS_SHEET, ts, ts), one_way=True),
        }

    # ------------------------------------------------------------------ fondo

    def _build_background(self, assets : AssetManager) -> list[BackgroundLayer]:
        horizon = self.HORIZON_Y
        far = self._scaled(assets.load_image(self.FAR_STRIP), self.FAR_HEIGHT)
        mid = self._scaled(assets.load_image(self.MID_STRIP), self.MID_HEIGHT)
        wall = self._scaled(assets.load_image(self.WALL_STRIP), self.WALL_HEIGHT)
        wall_top = self._floor_row() * self.TILE_SIZE + self.WALL_SINK - self.WALL_HEIGHT
        transparent_fog = (*self.FOG[:3], 0)
        transparent_shadow = (*self.SHADOW[:3], 0)

        layers : list[BackgroundLayer] = [
            # Cielo: negro arriba (lo que la luz no alcanza), claro solo en el horizonte
            GradientLayer(
                [(0.0, self.BLACK), (0.45, self.SKY), (horizon / Config.W_HEIGHT, self.FOG), (1.0, self.SHADOW)],
                height=Config.W_HEIGHT
            ),
            # L4: casilleros del tamaño de edificios, apoyados en el horizonte
            ImageLayer(far, parallax=Vector2(self.FAR_PARALLAX, self.FAR_PARALLAX),
                       offset=Vector2(0, horizon - self.FAR_HEIGHT), repeat_x=True, repeat_y=False, tint=self.L4),
            # Niebla del horizonte: se come la base de los casilleros
            GradientLayer(
                [(0.0, transparent_fog), (0.6, (*self.FOG[:3], 180)), (1.0, transparent_fog)],
                height=140, top=horizon - 90, parallax_y=self.FAR_PARALLAX
            ),
        ]
        layers += self._tigers(assets)
        layers += [
            # L3: el pasillo en ola, cargando puertas y sillas
            ImageLayer(mid, parallax=Vector2(self.MID_PARALLAX, self.MID_PARALLAX),
                       offset=Vector2(0, self.MID_TOP), repeat_x=True, repeat_y=False, tint=self.L3),
            # L2: el muro del pasillo, apoyado en el suelo; por sus huecos se ve el fondo
            ImageLayer(wall, parallax=Vector2(self.WALL_PARALLAX, self.WALL_PARALLAX),
                       offset=Vector2(0, wall_top), repeat_x=True, repeat_y=False, tint=self.L2),
            # Oscuridad que sube desde el suelo: lo cercano es casi negro
            GradientLayer(
                [(0.0, transparent_shadow), (0.45, (*self.SHADOW[:3], 200)), (1.0, self.SHADOW)],
                height=260, top=horizon - 20, parallax_y=self.DARKNESS_PARALLAX
            ),
        ]
        return layers

    def _build_foreground(self, assets : AssetManager) -> list[BackgroundLayer]:
        '''L0: lámparas, cables y una puerta colgando del techo, en negro puro delante del jugador.'''
        near = self._scaled(assets.load_image(self.NEAR_STRIP), self.NEAR_HEIGHT)
        return [
            ImageLayer(near, parallax=self.NEAR_PARALLAX, offset=Vector2(0, 0),
                       repeat_x=True, repeat_y=False, tint=self.BLACK),
        ]

    def _tigers(self, assets : AssetManager) -> list[BackgroundLayer]:
        '''Tigres en la niebla: parados en el horizonte, desaparecen cuando el jugador se acerca.'''
        layers : list[BackgroundLayer] = []
        for number, x, flip in self.TIGER_PLACEMENTS:
            image = self._scaled(assets.load_image(self.TIGERS.format(number)), self.TIGER_HEIGHT)
            position = Vector2(x, self.HORIZON_Y - image.get_height() + 6)    # +6: patas hundidas en la niebla
            layers.append(PresenceLayer(image, position, Vector2(self.PRESENCE_PARALLAX, self.PRESENCE_PARALLAX),
                                        tint=self.TIGER_TINT, flip_x=flip))
        return layers

    @staticmethod
    def _scaled(image : Surface, height : int) -> Surface:
        '''Copia reducida a ``height`` px de alto (conserva la proporción). Se hace una vez al cargar:
        con filtro suave, para que las siluetas grandes no se vean dentadas al achicarse.'''
        width = max(1, round(image.get_width() * height / image.get_height()))
        return pygame.transform.smoothscale(image, (width, height))
