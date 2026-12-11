from __future__ import annotations

from abc import ABC, abstractmethod
from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.ui.ui_skin import UiSkin


class VignetteLayout(ABC):
    '''Dónde va la imagen de una viñeta y dónde su texto (patrón Strategy): ``VignetteScene`` dibuja la
    imagen en ``frame``, encima lo que el layout ponga alrededor (``draw_chrome``) y el texto del narrador
    desde ``text_top``. Al pie siempre van los puntos de avance y las ayudas, alineados a ``SIDE``.'''

    SIDE : int = 80                 # px del borde de la pantalla a los puntos de avance y a "saltar"

    @abstractmethod
    def frame(self, viewport : Vector2) -> Rect:
        '''El rectángulo de la imagen en pantalla.'''

    @abstractmethod
    def text_top(self, box : Rect, viewport : Vector2, text_height : float) -> float:
        '''La y donde empieza el texto, que ocupa ``text_height`` px.'''

    def draw_chrome(self, renderer : Renderer, skin : UiSkin, box : Rect, viewport : Vector2) -> None:
        '''Lo que va encima de la imagen y debajo del texto (un marco, una sombra). Por defecto, nada.'''


class FullScreenLayout(VignetteLayout):
    '''La ilustración ocupa toda la pantalla (las viñetas en 16:9) y el texto va abajo, como un subtítulo,
    sobre una sombra suave (``UiSkin.text_shade``) que lo hace legible sobre cualquier imagen.'''

    BOTTOM : int = 72               # px desde el borde de abajo hasta el final del texto (deja lugar al pie)

    @override
    def frame(self, viewport : Vector2) -> Rect:
        return Rect(0, 0, round(viewport.x), round(viewport.y))

    @override
    def text_top(self, box : Rect, viewport : Vector2, text_height : float) -> float:
        return viewport.y - self.BOTTOM - text_height

    @override
    def draw_chrome(self, renderer : Renderer, skin : UiSkin, box : Rect, viewport : Vector2) -> None:
        shade = skin.scaled(skin.text_shade, box.width)
        renderer.draw(shade, Vector2(box.left, box.bottom - shade.get_height()))


class FramedLayout(VignetteLayout):
    '''La imagen en un cuadro de 1120x510 con el marco de la interfaz y el texto debajo, sobre el fondo
    oscuro (las viñetas viejas, de ese tamaño).'''

    MARGIN : tuple[int, int, int] = (80, 34, 176)       # (lados, arriba, abajo)
    GAP : int = 18                  # px entre el cuadro y el texto

    @override
    def frame(self, viewport : Vector2) -> Rect:
        side, top, bottom = self.MARGIN
        width, height = round(viewport.x), round(viewport.y)
        return Rect(side, top, width - 2 * side, height - top - bottom)

    @override
    def text_top(self, box : Rect, viewport : Vector2, text_height : float) -> float:
        return box.bottom + self.GAP

    @override
    def draw_chrome(self, renderer : Renderer, skin : UiSkin, box : Rect, viewport : Vector2) -> None:
        skin.frame.draw(renderer, box.inflate(2 * UiSkin.FRAME_OUTSET, 2 * UiSkin.FRAME_OUTSET))
