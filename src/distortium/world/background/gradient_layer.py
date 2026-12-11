import math
from typing import override

import pygame
from pygame import Surface, Vector2

from distortium.render.renderer import Renderer
from distortium.world.background.background_layer import BackgroundLayer


class GradientLayer(BackgroundLayer):
    '''Banda horizontal con un degradado vertical, de lado a lado de la pantalla.

    Sirve para el cielo (opaco, de borde a borde) y para las bandas de niebla u oscuridad entre
    capas (colores con alfa). El degradado es un asset: un PNG vertical de 1 px de ancho (una columna
    con el color de cada fila, de arriba hacia abajo, alfa incluido) que la capa estira al ancho de la
    pantalla. La altura de la banda es la de la imagen.

    ``top`` es la posición vertical de la banda en pantalla con la cámara en y = 0, y
    ``parallax_y`` cuánto la mueve la cámara en vertical (0: fija en pantalla). En horizontal
    siempre cubre la pantalla entera, así que no tiene parallax horizontal.

    La imagen estirada se construye la primera vez que se dibuja, al ancho de la escena visible
    (``Renderer.logical_size``), redondeado hacia arriba a ``WIDTH_STEP``, y se reconstruye solo si el
    zoom deja ver una escena más ancha. ``alpha`` (0-255) multiplica la opacidad de toda la banda
    (para que aparezca o se desvanezca, ver ``GloomLayer``).
    '''

    WIDTH_STEP = 128

    column : Surface
    height : int
    top : float
    parallax_y : float
    alpha : int
    _strip : Surface | None

    def __init__(self, column : Surface, top : float = 0.0, parallax_y : float = 0.0) -> None:
        super().__init__()
        if column.get_width() != 1:
            raise ValueError("El degradado debe ser una columna de 1 px de ancho")
        self.column = column
        self.height = column.get_height()
        self.top = top
        self.parallax_y = parallax_y
        self.alpha = 255
        self._strip = None

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.alpha <= 0:
            return
        logical = renderer.logical_size
        if self._strip is None or self._strip.get_width() < logical.x:
            width = math.ceil(logical.x / self.WIDTH_STEP) * self.WIDTH_STEP
            self._strip = pygame.transform.scale(self.column, (width, self.height))
        y = self.top - camera_offset.y * self.parallax_y
        if y >= logical.y or y + self.height <= 0:
            return
        renderer.draw(self._strip, Vector2(0, int(y)), alpha=self.alpha)
