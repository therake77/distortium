from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

import pygame
from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config


class TextCache:
    '''Texto -> imagen, para dibujar con cualquier ``Renderer`` (el renderer no sabe de fuentes).

    Cada texto se rasteriza una sola vez por tamaño con ``pygame.font``, en blanco, y se guarda: el color
    se pone al dibujar con el ``tint`` del renderer (sobre blanco da exactamente ese color), así un
    mismo texto en otro color no es otra imagen. Las ``Surface`` quedan en la caché, que es lo que
    ``Texture`` exige (las guarda con referencia débil): en OpenGL la textura de cada texto se sube una
    vez y se reutiliza.

    ``font_path``: un archivo de fuente (en ``assets/fonts/``, ver ``Config.UI_FONT``); ``None`` usa la
    fuente por defecto de pygame (provisional: no tiene glifos chinos).

    La caché guarda a lo sumo ``limit`` imágenes (``Config.TEXT_CACHE_LIMIT``) y descarta la que hace más
    que no se usa (LRU): un texto que cambia cada frame, como un cronómetro en pantalla, no la hace crecer
    sin fin. Los textos fijos de un menú se usan en cada frame, así que nunca son los descartados.
    '''

    MISSING : str = "\U0010FFFD"         # un carácter de uso privado: ninguna fuente lo dibuja

    font_path : Path | None
    limit : int
    _fonts : dict[int, pygame.font.Font]
    _images : OrderedDict[tuple[str, int], Surface]      # de la menos a la más usada hace poco

    def __init__(self, font_path : Path | None = None, limit : int = Config.TEXT_CACHE_LIMIT) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_path = font_path
        self.limit = max(1, limit)
        self._fonts = {}
        self._images = OrderedDict()

    @classmethod
    def from_config(cls) -> TextCache:
        '''Con la fuente de ``Config.UI_FONT`` (o la de pygame si no hay).'''
        return cls(Config.ASSETS_DIR / Config.UI_FONT if Config.UI_FONT is not None else None)

    def image(self, text : str, size : int) -> Surface:
        '''La imagen (blanca, con alfa) de ``text`` a ``size`` px.'''
        key = (text, size)
        image = self._images.get(key)
        if image is not None:
            self._images.move_to_end(key)
            return image
        image = self._font(size).render(text, True, (255, 255, 255))
        if pygame.display.get_surface() is not None:
            image = image.convert_alpha()       # más rápido de dibujar (como las imágenes del AssetManager)
        self._images[key] = image
        while len(self._images) > self.limit:
            self._images.popitem(last=False)
        return image

    @property
    def cached(self) -> int:
        '''Cuántas imágenes de texto hay guardadas.'''
        return len(self._images)

    def renders(self, text : str, size : int) -> bool:
        '''¿La fuente tiene todos los caracteres de ``text``? (la de pygame no tiene glifos chinos: sin
        esto se dibujarían cajas vacías). Un carácter que falta se dibuja igual que ``MISSING``, un código
        que ninguna fuente tiene: se compara contra esa caja.'''
        font = self._font(size)
        missing = self._glyph(font, self.MISSING)
        return all(char.isspace() or self._glyph(font, char) != missing for char in text)

    @staticmethod
    def _glyph(font : pygame.font.Font, char : str) -> tuple[tuple[int, int], bytes]:
        image = font.render(char, True, (255, 255, 255))
        return image.get_size(), pygame.image.tobytes(image, "RGBA")

    def measure(self, text : str, size : int) -> Vector2:
        return Vector2(self.image(text, size).get_size())

    def draw(
            self,
            renderer : Renderer,
            text : str,
            position : Vector2,
            size : int,
            color : Color,
            align : str = "left"
        ) -> None:
        '''Dibuja ``text`` con la esquina superior en ``position``: ``align`` dice qué esquina
        ("left": la izquierda, "center": el centro del borde de arriba, "right": la derecha).'''
        if not text:
            return
        image = self.image(text, size)
        x = position.x
        if align == "center":
            x -= image.get_width() / 2
        elif align == "right":
            x -= image.get_width()
        renderer.draw(image, Vector2(round(x), round(position.y)), tint=color)

    def _font(self, size : int) -> pygame.font.Font:
        font = self._fonts.get(size)
        if font is None:
            font = pygame.font.Font(str(self.font_path) if self.font_path is not None else None, size)
            self._fonts[size] = font
        return font
