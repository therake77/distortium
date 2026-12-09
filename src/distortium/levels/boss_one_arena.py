import random

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.bosses.tiger.pillar import Pillar, PillarSprite
from distortium.bosses.tiger.tiger_fight import TigerFight
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_tuning import TigerTuning
from distortium.bosses.tiger.whisperer_rig import WhispererRig
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.floor_one import FloorOneLevel as F
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.render.renderer import Color
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.provisional_hud import ProvisionalHud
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


class BossOneArenaLevel:
    '''Arena del jefe 1 (三人成虎, temp/jefes.md): una sala amplia y oscura del piso 1.

    Reutiliza las capas de ``FloorOneLevel`` (cielo en degradado, casilleros L4, niebla, tigres de la
    niebla, pasillo en ola L3, muro L2, oscuridad, suelo en tira, primer plano L0) con la paleta más
    oscura y una banda negra arriba, para que se sienta cerrada. Las rutas de arte salen de
    ``FloorOneLevel``: si cambia el arte del piso, la arena lo sigue.

    Contenido: suelo corrido con barreras invisibles a los lados, tres marcas en el suelo donde después
    suben los pilares, los tres pilares (abajo), el jugador, el director de la pelea (``TigerFight``) y
    el HUD provisional. Expone ``world``, ``player``, ``bounds`` y ``fight``.
    '''

    TILE_SIZE : int = 32
    COLUMNS : int = 48                      # 1536 px: un poco más ancha que la pantalla
    ROWS : int = 23
    FLOOR_ROW : int = 20                    # el suelo empieza en y = 640
    BARRIER_COLUMNS : int = 2
    BARRIER_EXTRA_ROWS : int = 20
    PLAYER_SPAWN_X : int = 220
    TIGER_SPAWN_X : int = 1180
    PILLAR_XS : tuple[int, int, int] = (338, 768, 1198)     # centros de los pilares (y de las marcas)
    PILLAR_HEIGHT : int = 500
    PILLAR_TINT : Color = (30, 26, 34)      # casi negro como el suelo, apenas levantado para que el profesor (negro) se lea encima
    RANDOM_SEED : int | None = None         # fijo: la pelea se repite igual (pruebas)

    # Paleta: la del piso 1, oscurecida
    DARKEN : float = 0.5
    TOP_DARKNESS_HEIGHT : int = 260         # banda negra que baja desde el techo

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
    bounds : Rect
    fight : TigerFight

    def __init__(self, assets : AssetManager, input_state : InputState) -> None:
        ts = self.TILE_SIZE
        self.bounds = Rect(0, 0, self.COLUMNS * ts, self.ROWS * ts)
        floor_y = self.FLOOR_ROW * ts
        arena = ArenaBounds(0, self.bounds.width, floor_y)

        sprite = PillarSprite(assets, self.PILLAR_HEIGHT)
        pillars = [Pillar(sprite, x, floor_y, self.PILLAR_TINT) for x in self.PILLAR_XS]
        marks = [FloorMark(x, floor_y) for x in self.PILLAR_XS]

        layers : list[TileLayer | StripLayer] = [self._floor_layer(), *self._barriers()]
        layers += [pillar.layer for pillar in pillars]
        layers.append(self._ground_strip(assets, floor_y))
        self.world = World(Background(self._background(assets, floor_y)), Ground(layers),
                           foreground=Background(self._foreground(assets)))

        spawn = Vector2(self.PLAYER_SPAWN_X, floor_y - Player.BODY_HEIGHT)
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        for entity in (*marks, *pillars, self.player):
            self.world.add(entity)

        self.fight = TigerFight(
            self.world, self.player, arena, spawn, self.TIGER_SPAWN_X,
            Skeleton.load(TigerRig.spec(), assets, TigerTuning.HEIGHT),
            Skeleton.load(WhispererRig.spec(), assets, TigerTuning.FIGURE_REST_HEIGHT),
            pillars, marks, random.Random(self.RANDOM_SEED),
        )
        self.world.add_system(self.fight)
        assert self.player.health is not None
        self.world.hud = Background([ProvisionalHud(self.player.health, self.fight, TigerTuning.PHASE_TWO_AT)])

    # ------------------------------------------------------------------ suelo

    def _floor_layer(self) -> TileLayer:
        '''Suelo corrido: colisiona pero no se dibuja (lo dibuja la tira).'''
        ts = self.TILE_SIZE
        grid = ["." * self.COLUMNS if y < self.FLOOR_ROW else "#" * self.COLUMNS for y in range(self.ROWS)]
        floor = Material.load_single(Surface((ts, ts), pygame.SRCALPHA), solid=True, visible=False)
        return TileLayer(grid, {"#": floor}, ts)

    def _barriers(self) -> list[TileLayer]:
        '''Barrera invisible a cada lado, justo fuera de lo que la cámara muestra (como en el piso 1).'''
        ts = self.TILE_SIZE
        wall = Material.load_single(Surface((ts, ts), pygame.SRCALPHA), solid=True, visible=False, grippable=False)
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
        return StripLayer(image, floor_y, tint=F.GROUND_TINT)

    # ------------------------------------------------------------------ fondo

    def _background(self, assets : AssetManager, floor_y : int) -> list[BackgroundLayer]:
        dark = self._dark
        horizon = self.HORIZON_Y
        far = self._scaled(assets.load_image(F.FAR_STRIP), self.FAR_HEIGHT)
        mid = self._scaled(assets.load_image(F.MID_STRIP), self.MID_HEIGHT)
        wall = self._scaled(assets.load_image(F.WALL_STRIP), self.WALL_HEIGHT)
        fog = dark(F.FOG, 0.8)
        shadow = F.SHADOW
        layers : list[BackgroundLayer] = [
            GradientLayer([(0.0, F.BLACK), (0.5, dark(F.SKY)), (horizon / Config.W_HEIGHT, fog), (1.0, shadow)],
                          height=Config.W_HEIGHT),
            ImageLayer(far, parallax=Vector2(F.FAR_PARALLAX, F.FAR_PARALLAX), offset=Vector2(0, horizon - self.FAR_HEIGHT),
                       repeat_x=True, repeat_y=False, tint=dark(F.L4)),
            GradientLayer([(0.0, (*fog[:3], 0)), (0.6, (*fog[:3], 170)), (1.0, (*fog[:3], 0))],
                          height=140, top=horizon - 90, parallax_y=F.FAR_PARALLAX),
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
            GradientLayer([(0.0, (*shadow[:3], 0)), (0.45, (*shadow[:3], 210)), (1.0, shadow)],
                          height=260, top=horizon - 10, parallax_y=F.DARKNESS_PARALLAX),
            # Techo cerrado: oscuridad que baja desde arriba
            GradientLayer([(0.0, F.BLACK), (0.5, (*F.BLACK[:3], 200)), (1.0, (*F.BLACK[:3], 0))],
                          height=self.TOP_DARKNESS_HEIGHT),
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
