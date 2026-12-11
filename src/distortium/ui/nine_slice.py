from __future__ import annotations

import pygame
from pygame import Rect, Surface, Vector2

from distortium.render.renderer import Color, Renderer


class NineSlice:
    '''Una imagen de marco que se estira a cualquier tamaño sin deformar las esquinas (*9-slice*).

    ``border`` px de cada lado de ``image`` son el borde: las cuatro esquinas se copian tal cual, los lados se
    estiran a lo largo (o, con ``tile``, se repiten: una trenza o un patrón no se deforma en un panel largo) y
    el centro se estira en las dos direcciones. El marco armado para cada tamaño se guarda
    (patrón Flyweight): un panel quieto no arma una imagen nueva por frame, y en OpenGL su textura se sube
    una sola vez (``Texture`` guarda las ``Surface`` con referencia débil: la caché las mantiene vivas).

    Si el tamaño pedido es menor que los dos bordes juntos, se dibuja la imagen escalada entera.
    '''

    CACHE_LIMIT : int = 48          # tamaños distintos guardados (los paneles de una pantalla son pocos)

    image : Surface
    border : int
    tile : bool
    _built : dict[tuple[int, int], Surface]

    def __init__(self, image : Surface, border : int, tile : bool = False) -> None:
        self.image = image
        self.border = max(0, min(border, image.get_width() // 2, image.get_height() // 2))
        self.tile = tile
        self._built = {}

    def surface(self, width : int, height : int) -> Surface:
        '''El marco armado a ``width`` x ``height`` px.'''
        key = (max(1, width), max(1, height))
        built = self._built.get(key)
        if built is None:
            built = self._build(*key)
            if len(self._built) >= self.CACHE_LIMIT:
                self._built.pop(next(iter(self._built)))
            self._built[key] = built
        return built

    def draw(self, renderer : Renderer, rect : Rect, tint : Color | None = None, alpha : int = 255) -> None:
        renderer.draw(self.surface(rect.width, rect.height), Vector2(rect.topleft), tint=tint, alpha=alpha)

    def _build(self, width : int, height : int) -> Surface:
        b = self.border
        if width < 2 * b or height < 2 * b:
            return pygame.transform.smoothscale(self.image, (width, height))
        image = self.image
        iw, ih = image.get_size()
        result = Surface((width, height), pygame.SRCALPHA)
        # (x de origen, ancho de origen, x de destino, ancho de destino) por columna; igual por fila
        columns = ((0, b, 0, b), (b, iw - 2 * b, b, width - 2 * b), (iw - b, b, width - b, b))
        rows = ((0, b, 0, b), (b, ih - 2 * b, b, height - 2 * b), (ih - b, b, height - b, b))
        for sx, sw, dx, dw in columns:
            for sy, sh, dy, dh in rows:
                if sw <= 0 or sh <= 0 or dw <= 0 or dh <= 0:
                    continue
                piece = image.subsurface(Rect(sx, sy, sw, sh))
                edge = (sw == b) != (sh == b)           # un lado: borde en una dirección, tramo en la otra
                if self.tile and edge:
                    self._repeat(result, piece, Rect(dx, dy, dw, dh), along_x=sh == b)
                    continue
                if (sw, sh) != (dw, dh):
                    piece = pygame.transform.scale(piece, (dw, dh))
                result.blit(piece, (dx, dy))
        if pygame.display.get_surface() is not None:
            result = result.convert_alpha()
        return result

    @staticmethod
    def _repeat(result : Surface, piece : Surface, area : Rect, along_x : bool) -> None:
        '''Repite ``piece`` a lo largo de ``area`` (en x o en y); la última copia se corta.'''
        length = area.width if along_x else area.height
        step = piece.get_width() if along_x else piece.get_height()
        offset = 0
        while offset < length:
            size = min(step, length - offset)
            crop = Rect(0, 0, size, piece.get_height()) if along_x else Rect(0, 0, piece.get_width(), size)
            target = (area.x + offset, area.y) if along_x else (area.x, area.y + offset)
            result.blit(piece.subsurface(crop), target)
            offset += step
