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
    fuente por defecto de pygame. ``fallback``: otra ``TextCache`` para los textos que esta fuente no puede
    dibujar entera (patrón Chain of Responsibility): Spectral no tiene glifos chinos y los proverbios salen
    de ``Config.UI_FONT_CJK``. Si el respaldo tampoco puede, el texto sale con esta fuente.

    La caché guarda a lo sumo ``limit`` imágenes (``Config.TEXT_CACHE_LIMIT``) y descarta la que hace más
    que no se usa (LRU): un texto que cambia cada frame, como un cronómetro en pantalla, no la hace crecer
    sin fin. Los textos fijos de un menú se usan en cada frame, así que nunca son los descartados.
    '''

    MISSING : str = "\U0010FFFD"         # un carácter de uso privado: ninguna fuente lo dibuja
    PROBE_SIZE : int = 24                # tamaño con que se comprueba si la fuente tiene los caracteres

    font_path : Path | None
    limit : int
    fallback : TextCache | None
    _fonts : dict[int, pygame.font.Font]
    _images : OrderedDict[tuple[str, int], Surface]      # de la menos a la más usada hace poco
    _covered : dict[str, bool]                          # ¿esta fuente dibuja el texto entero?

    def __init__(self, font_path : Path | None = None, limit : int = Config.TEXT_CACHE_LIMIT,
                 fallback : TextCache | None = None) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_path = font_path
        self.limit = max(1, limit)
        self.fallback = fallback
        self._fonts = {}
        self._images = OrderedDict()
        self._covered = {}

    @classmethod
    def from_config(cls) -> TextCache:
        '''Con la fuente de ``Config.UI_FONT`` (o la de pygame si no hay) y, de respaldo, la de
        ``Config.UI_FONT_CJK``.'''
        fallback = cls(Config.ASSETS_DIR / Config.UI_FONT_CJK) if Config.UI_FONT_CJK is not None else None
        return cls(Config.ASSETS_DIR / Config.UI_FONT if Config.UI_FONT is not None else None, fallback=fallback)

    def image(self, text : str, size : int) -> Surface:
        '''La imagen (blanca, con alfa) de ``text`` a ``size`` px.'''
        key = (text, size)
        image = self._images.get(key)
        if image is not None:
            self._images.move_to_end(key)
            return image
        if self.fallback is not None and not self._covers(text) and self.fallback.renders(text, size):
            image = self.fallback.image(text, size)     # ya convertida: es la misma imagen, guardada en las dos
        else:
            image = self._font(size).render(text, True, (255, 255, 255))
            if pygame.display.get_surface() is not None:
                image = image.convert_alpha()   # más rápido de dibujar (como las imágenes del AssetManager)
        self._images[key] = image
        while len(self._images) > self.limit:
            self._images.popitem(last=False)
        return image

    @property
    def cached(self) -> int:
        '''Cuántas imágenes de texto hay guardadas.'''
        return len(self._images)

    def renders(self, text : str, size : int) -> bool:
        '''¿Se puede dibujar ``text`` entero, con esta fuente o con la de respaldo? (sin esto, los
        caracteres que faltan salen como cajas vacías).'''
        if self._covers(text):
            return True
        return self.fallback is not None and self.fallback.renders(text, size)

    def _covers(self, text : str) -> bool:
        '''¿Esta fuente (sin respaldo) tiene todos los caracteres de ``text``? Un carácter que falta se
        dibuja igual que ``MISSING``, un código que ninguna fuente tiene: se compara contra esa caja. El
        resultado se guarda por texto (no depende del tamaño).'''
        covered = self._covered.get(text)
        if covered is None:
            font = self._font(self.PROBE_SIZE)
            missing = self._glyph(font, self.MISSING)
            covered = all(char.isspace() or self._glyph(font, char) != missing for char in text)
            self._covered[text] = covered
        return covered

    @staticmethod
    def _glyph(font : pygame.font.Font, char : str) -> tuple[tuple[int, int], bytes]:
        image = font.render(char, True, (255, 255, 255))
        return image.get_size(), pygame.image.tobytes(image, "RGBA")

    def measure(self, text : str, size : int) -> Vector2:
        return Vector2(self.image(text, size).get_size())

    def wrap(self, text : str, size : int, width : float) -> list[str]:
        '''``text`` partido en líneas de a lo sumo ``width`` px (por palabras; una palabra más larga que
        ``width`` queda sola en su línea). Mide con la fuente sin pasar por la caché de imágenes.'''
        font = self._font(size)
        lines : list[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}" if current else word
            if current and font.size(candidate)[0] > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        return lines

    def draw_paragraph(
            self,
            renderer : Renderer,
            text : str,
            top_center : Vector2,
            size : int,
            color : Color,
            width : float,
            leading : float = 1.35
        ) -> float:
        '''Dibuja ``text`` en líneas centradas de a lo sumo ``width`` px, desde ``top_center`` hacia abajo, con
        ``leading`` veces el tamaño de interlineado. Devuelve el alto que ocupó.'''
        step = size * leading
        lines = self.wrap(text, size, width)
        for index, line in enumerate(lines):
            self.draw(renderer, line, Vector2(top_center.x, top_center.y + index * step), size, color, "center")
        return len(lines) * step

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
