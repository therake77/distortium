from __future__ import annotations

import math
from typing import override

from pygame import Rect, Surface, Vector2

from distortium.render.renderer import Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class MoonReflection(TileLayer):
    '''El fondo del pozo antes de la pelea: agua negra con el reflejo de la luna llena, que se pisa.

    Es una ``TileLayer`` de celdas sólidas invisibles (la colisión: el jugador camina encima) que en lugar
    de dibujar tiles dibuja una sola imagen, ``reflejo.png``, con el borde de arriba de la imagen en la
    superficie del agua. Al empezar la pelea la arena la quita del suelo del mundo y el reflejo se rompe
    en los pedazos de la luna (``MoonField``).

    El PNG es más ancho que la arena: ``load`` recorta la parte que la cubre, con el reflejo de la luna
    centrado en ``moon_x`` (relativo al borde izquierdo de la arena, donde está el trono).
    '''

    IMAGE : str = "sprites/rana/luna/reflejo.png"
    MOON_CENTER : int = 1086            # x del centro del reflejo de la luna dentro del PNG
    TILE : int = 32
    ROWS : int = 3                      # grosor de la colisión (que nada la atraviese al caer rápido)

    image : Surface
    margin : int                        # px transparentes entre el borde de arriba de la imagen y el agua

    def __init__(self, image : Surface, origin_x : float, water_y : float) -> None:
        columns = math.ceil(image.get_width() / self.TILE)
        super().__init__(["#" * columns] * self.ROWS, {"#": Material.invisible(solid=True)}, self.TILE,
                         origin=Vector2(origin_x, water_y))
        self.image = image
        self.margin = image.get_bounding_rect().top

    @classmethod
    def load(cls, assets : AssetManager, origin_x : float, water_y : float, width : int, moon_x : float) -> MoonReflection:
        source = assets.load_image(cls.IMAGE)
        left = max(0, min(source.get_width() - width, round(cls.MOON_CENTER - moon_x)))
        strip = source.subsurface(Rect(left, 0, min(width, source.get_width()), source.get_height())).copy()
        return cls(strip, origin_x, water_y)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        view = Rect(camera_offset, renderer.logical_size)
        box = Rect(self.origin.x, self.origin.y - self.margin, self.image.get_width(), self.image.get_height())
        if not box.colliderect(view):
            return
        renderer.draw(self.image, Vector2(round(box.x - camera_offset.x), round(box.y - camera_offset.y)))
