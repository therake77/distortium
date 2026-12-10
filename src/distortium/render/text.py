from __future__ import annotations

from pathlib import Path

import pygame
from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer


class TextCache:
    '''Texto -> imagen, para dibujar con cualquier ``Renderer`` (el renderer no sabe de fuentes).

    Cada texto se rasteriza una sola vez por tamaño con ``pygame.font``, en blanco, y se guarda: el color
    se pone al dibujar con el ``tint`` del renderer (sobre blanco da exactamente ese color), así un
    mismo texto en otro color no es otra imagen. Las ``Surface`` quedan en la caché, que es lo que
    ``Texture`` exige (las guarda con referencia débil): en OpenGL la textura de cada texto se sube una
    vez y se reutiliza.

    ``font_path``: un archivo de fuente (en ``assets/fonts/``, ver ``Config.UI_FONT``); ``None`` usa la
    fuente por defecto de pygame (provisional: no tiene glifos chinos). La caché no se limpia: los menús
    tienen pocos textos. Un texto que cambia cada frame (un cronómetro en pantalla) llenaría la caché;
    si hace falta, se le agrega un límite.
    '''

    font_path : Path | None
    _fonts : dict[int, pygame.font.Font]
    _images : dict[tuple[str, int], Surface]

    def __init__(self, font_path : Path | None = None) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_path = font_path
        self._fonts = {}
        self._images = {}

    def image(self, text : str, size : int) -> Surface:
        '''La imagen (blanca, con alfa) de ``text`` a ``size`` px.'''
        key = (text, size)
        image = self._images.get(key)
        if image is None:
            image = self._font(size).render(text, True, (255, 255, 255))
            if pygame.display.get_surface() is not None:
                image = image.convert_alpha()       # más rápido de dibujar (como las imágenes del AssetManager)
            self._images[key] = image
        return image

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
