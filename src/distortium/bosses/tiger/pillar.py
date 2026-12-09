from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame
from pygame import Surface, Vector2

from distortium.entities.base import Entity
from distortium.entities.effects import MistEffect
from distortium.render.renderer import Color, Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material

if TYPE_CHECKING:
    from distortium.world.base import World


@dataclass(frozen=True)
class Ledge:
    '''Un saliente del pilar donde se puede parar, medido sobre el PNG original (``PillarSprite.IMAGE``).

    ``top``: y del borde superior del asiento. ``left``/``right``: extremo horizontal de la tabla.
    '''

    top : float
    left : float
    right : float


class PillarSprite:
    '''El pilar de sillas apiladas (máscara blanca, se tiñe) a su tamaño en pantalla, compartido por los
    tres pilares, y los recortes que se usan mientras sube.

    Mientras sube, solo se ve la parte que asomó por encima del suelo: se dibuja un recorte de la parte
    de arriba de la imagen. Los recortes se cuantizan cada ``CROP_STEP`` px y se guardan (son
    ``subsurface``: no copian píxeles), así ambos backends reutilizan las mismas texturas.

    ``LEDGES``: los asientos que sobresalen alternando lados, más la tabla plana de arriba, medidos sobre
    el arte. La colisión los ensancha ``LEDGE_MARGIN`` px hacia afuera para que trepar sea cómodo.
    '''

    IMAGE : str = "sprites/pilar/n1_pilar.png"
    CROP_STEP : int = 4
    LEDGES : tuple[Ledge, ...] = (
        Ledge(2, 9, 293),           # tabla plana de arriba (donde se agacha la figura)
        Ledge(149, 140, 262),       # derecha
        Ledge(281, 2, 160),         # izquierda
        Ledge(454, 140, 280),
        Ledge(617, 14, 160),
        Ledge(766, 140, 282),
        Ledge(916, 11, 160),
        Ledge(1062, 140, 284),
        Ledge(1210, 11, 160),
        Ledge(1388, 140, 262),
    )

    image : Surface
    scale : float
    _crops : dict[int, Surface]

    def __init__(self, assets : AssetManager, height : int) -> None:
        original = assets.load_image(self.IMAGE)
        self.scale = height / original.get_height()
        width = max(1, round(original.get_width() * self.scale))
        self.image = pygame.transform.smoothscale(original, (width, height))
        self._crops = {}

    @property
    def size(self) -> Vector2:
        return Vector2(self.image.get_size())

    def crop(self, visible : float) -> Surface | None:
        '''La parte de arriba del pilar de ``visible`` px de alto (cuantizada), o ``None`` si no asoma.'''
        height = self.image.get_height()
        step = min(height, round(visible / self.CROP_STEP) * self.CROP_STEP)
        if step <= 0:
            return None
        if step >= height:
            return self.image
        if step not in self._crops:
            self._crops[step] = self.image.subsurface((0, 0, self.image.get_width(), step))
        return self._crops[step]


class Pillar(Entity):
    '''Un pilar de la arena: sube del suelo SOLO como animación y, ya arriba, es geometría fija.

    La colisión es una ``TileLayer`` de plataformas one-way finas (``TILE`` px) en los asientos del
    dibujo, que vive en el suelo del nivel con ``collidable`` apagado hasta que el pilar termina de
    subir. Como todo es one-way, activarla nunca puede dejar al jugador encerrado dentro del pilar:
    si estaba dentro, cae al saliente de abajo o al suelo. Al bajar se apaga antes de moverse.
    '''

    DRAW_LAYER : int = 20
    TILE : int = 8
    LEDGE_MARGIN : int = 8          # px extra de cada saliente hacia afuera (más generoso que el dibujo)
    DUST_EVERY : float = 0.18

    sprite : PillarSprite
    center_x : float
    floor_y : float
    tint : Color
    layer : TileLayer
    progress : float                # 0 abajo (oculto), 1 arriba
    direction : int                 # 1 subiendo, -1 bajando, 0 quieto
    duration : float
    delay : float
    _dust : float

    def __init__(self, sprite : PillarSprite, center_x : float, floor_y : float, tint : Color) -> None:
        size = sprite.size
        super().__init__(Vector2(center_x - size.x / 2, floor_y - size.y))
        self.sprite = sprite
        self.center_x = center_x
        self.floor_y = floor_y
        self.tint = tint
        self.layer = self._build_layer()
        self.progress = 0.0
        self.direction = 0
        self.duration = 1.0
        self.delay = 0.0
        self._dust = 0.0

    # ------------------------------------------------------------------ órdenes

    def raise_up(self, duration : float, delay : float = 0.0) -> None:
        self.direction = 1
        self.duration = duration
        self.delay = delay

    def lower(self, duration : float) -> None:
        self.layer.collidable = False
        self.direction = -1
        self.duration = duration
        self.delay = 0.0

    def snap_down(self) -> None:
        self.layer.collidable = False
        self.progress = 0.0
        self.direction = 0

    # ------------------------------------------------------------------ consultas

    @property
    def is_up(self) -> bool:
        return self.progress >= 1.0 and self.direction == 0

    @property
    def is_down(self) -> bool:
        return self.progress <= 0.0 and self.direction == 0

    @property
    def visible_height(self) -> float:
        '''Alto que asoma sobre el suelo (con una curva suave al arrancar y al frenar).'''
        p = self.progress
        return self.sprite.size.y * p * p * (3 - 2 * p)

    @property
    def top_y(self) -> float:
        '''y del mundo de la tabla de arriba en este momento.'''
        return self.floor_y - self.visible_height + PillarSprite.LEDGES[0].top * self.sprite.scale

    # ------------------------------------------------------------------ simulación

    @override
    def update(self, dt : float, world : World) -> None:
        if self.direction == 0:
            return
        if self.delay > 0:
            self.delay -= dt
            return
        self.progress += self.direction * dt / max(self.duration, 1e-6)
        self._dust -= dt
        if self._dust <= 0:
            self._dust = self.DUST_EVERY
            width = self.sprite.size.x
            for side in (-1, 1):
                world.add(MistEffect(Vector2(self.center_x + side * width * 0.5, self.floor_y - 4), 10, 34, 0.7,
                                     (170, 164, 168, 200), velocity=Vector2(side * 40, -12), squash=0.45))
            world.shake(0.06)
        if self.progress >= 1.0:
            self.progress = 1.0
            self.direction = 0
            self.layer.collidable = True        # recién ahora: los pilares son geometría fija
            world.shake(0.3)
        elif self.progress <= 0.0:
            self.progress = 0.0
            self.direction = 0

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        visible = self.visible_height
        crop = self.sprite.crop(visible)
        if crop is None:
            return
        # Temblor mientras sube o baja: un píxel de lado a lado
        jitter = 0 if self.direction == 0 else (1 if int(self.progress * 60) % 2 else -1)
        x = self.center_x - crop.get_width() / 2 + jitter - camera_offset.x
        y = self.floor_y - crop.get_height() - camera_offset.y
        renderer.draw(crop, Vector2(round(x), round(y)), tint=self.tint)

    # ------------------------------------------------------------------ colisión

    def _build_layer(self) -> TileLayer:
        '''Las one-way de los salientes, en una rejilla fina anclada a la esquina del pilar ya arriba.'''
        ts = self.TILE
        scale = self.sprite.scale
        size = self.sprite.size
        margin = self.LEDGE_MARGIN
        origin = Vector2(round(self.center_x - size.x / 2) - margin, round(self.floor_y - size.y))
        columns = math.ceil((size.x + 2 * margin) / ts)
        rows = math.ceil(size.y / ts)
        grid = [["."] * columns for _ in range(rows)]
        middle = size.x / 2
        for ledge in PillarSprite.LEDGES:
            row = min(rows - 1, round(ledge.top * scale / ts))
            left, right = ledge.left * scale, ledge.right * scale
            # Hacia afuera, el saliente se ensancha ``margin``
            if left < middle * 0.5:
                left -= margin
            if right > middle * 1.5:
                right += margin
            first = max(0, math.floor((left + margin) / ts))
            last = min(columns - 1, math.ceil((right + margin) / ts) - 1)
            for column in range(first, last + 1):
                grid[row][column] = "="
        ledge_tile = Material.load_single(Surface((ts, ts), pygame.SRCALPHA), one_way=True, visible=False)
        return TileLayer(["".join(row) for row in grid], {"=": ledge_tile}, ts, origin=origin, collidable=False)
