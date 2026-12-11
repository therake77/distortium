from __future__ import annotations

from collections.abc import Callable

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config


class Button:
    '''Un botón de menú: un rectángulo en pantalla, su texto y lo que hace al elegirlo (``on_press``).

    No lee la entrada: lo maneja un ``Menu`` (foco, mouse, confirmar). Se dibuja como una opción de
    tarjeta: fondo translúcido con un borde fino; con foco, el borde en rojo (``Config.UI_ACCENT``), el
    fondo más cálido y el texto claro. ``enabled`` en False lo deja visible pero apagado y no se puede
    elegir.
    '''

    TEXT_SIZE : int = 28
    BORDER : int = 1

    label : str
    rect : Rect
    on_press : Callable[[], None]
    enabled : bool

    def __init__(self, label : str, on_press : Callable[[], None], rect : Rect | None = None, enabled : bool = True) -> None:
        self.label = label
        self.on_press = on_press
        self.rect = Rect(rect) if rect is not None else Rect(0, 0, 0, 0)
        self.enabled = enabled

    def contains(self, point : Vector2) -> bool:
        return self.rect.collidepoint(point.x, point.y)

    def draw(self, renderer : Renderer, text : TextCache, focused : bool) -> None:
        active = focused and self.enabled
        renderer.fill_rect(self.rect.inflate(self.BORDER * 2, self.BORDER * 2), Config.UI_ACCENT if active else Config.UI_CARD_BORDER)
        renderer.fill_rect(self.rect, Config.UI_BUTTON_FOCUS if active else Config.UI_BUTTON)
        color = Config.UI_TEXT if active else Config.UI_TEXT_DIM
        height = text.measure(self.label, self.TEXT_SIZE).y
        alpha = 255 if self.enabled else 110
        text.draw(renderer, self.label, Vector2(self.rect.centerx, self.rect.centery - height / 2), self.TEXT_SIZE,
                  (*color, alpha), "center")
