from typing import override

import pygame
from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.world.background.background_layer import BackgroundLayer


class GradientLayer(BackgroundLayer):
    '''Banda horizontal con un degradado vertical, de lado a lado de la pantalla.

    Sirve para el cielo (opaco, de borde a borde) y para las bandas de niebla u oscuridad entre
    capas (colores con alfa). El cielo se genera en código: no es un asset.

    ``stops``: pares ``(posición, color)`` de arriba hacia abajo, con la posición de 0 (borde
    superior de la banda) a 1 (borde inferior). Entre dos paradas el color se interpola; antes de
    la primera y después de la última se mantiene el de la parada más cercana. Los colores RGB se
    toman como opacos.

    ``top`` es la posición vertical de la banda en pantalla con la cámara en y = 0, y
    ``parallax_y`` cuánto la mueve la cámara en vertical (0: fija en pantalla). En horizontal
    siempre cubre la pantalla entera, así que no tiene parallax horizontal.

    La imagen se construye la primera vez que se dibuja, al ancho del renderer, y se reconstruye
    solo si ese ancho cambia. ``alpha`` (0-255) multiplica la opacidad de toda la banda (para que
    aparezca o se desvanezca, ver ``GloomLayer``).
    '''

    stops : list[tuple[float, tuple[int, int, int, int]]]
    height : int
    top : float
    parallax_y : float
    alpha : int
    _strip : Surface | None

    def __init__(
            self,
            stops : list[tuple[float, Color]],
            height : int,
            top : float = 0.0,
            parallax_y : float = 0.0
        ) -> None:
        super().__init__()
        if not stops:
            raise ValueError("Un degradado necesita al menos una parada de color")
        if height <= 0:
            raise ValueError("La altura del degradado debe ser positiva")
        self.stops = sorted(((position, self._rgba(color)) for position, color in stops), key=lambda stop: stop[0])
        self.height = height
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
        width = int(renderer.size.x)
        if self._strip is None or self._strip.get_width() != width:
            self._strip = self._build(width)
        y = self.top - camera_offset.y * self.parallax_y
        if y >= renderer.size.y or y + self.height <= 0:
            return
        renderer.draw(self._strip, Vector2(0, int(y)), alpha=self.alpha)

    def color_at(self, t : float) -> tuple[int, int, int, int]:
        '''Color del degradado en la posición ``t`` (0 arriba, 1 abajo).'''
        if t <= self.stops[0][0]:
            return self.stops[0][1]
        for (t0, c0), (t1, c1) in zip(self.stops, self.stops[1:]):
            if t <= t1:
                k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                return (
                    round(c0[0] + (c1[0] - c0[0]) * k),
                    round(c0[1] + (c1[1] - c0[1]) * k),
                    round(c0[2] + (c1[2] - c0[2]) * k),
                    round(c0[3] + (c1[3] - c0[3]) * k),
                )
        return self.stops[-1][1]

    def _build(self, width : int) -> Surface:
        '''Una columna de 1 px con el degradado, estirada al ancho pedido.'''
        column = Surface((1, self.height), pygame.SRCALPHA)
        last = max(self.height - 1, 1)
        for y in range(self.height):
            column.set_at((0, y), self.color_at(y / last))
        return pygame.transform.scale(column, (width, self.height))

    @staticmethod
    def _rgba(color : Color) -> tuple[int, int, int, int]:
        return (color[0], color[1], color[2], color[3]) if len(color) == 4 else (color[0], color[1], color[2], 255)
