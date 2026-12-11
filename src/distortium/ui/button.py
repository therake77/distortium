from __future__ import annotations

from collections.abc import Callable

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.ui.ui_skin import UiSkin


class Button:
    '''Un botón de menú: un rectángulo en pantalla, su texto y lo que hace al elegirlo (``on_press``).

    No lee la entrada: lo maneja un ``Menu`` (foco, mouse, confirmar). Se dibuja sin caja, como texto
    (``rect`` es solo el área que responde al mouse): apagado, en gris; con foco, claro, con el diapasón que
    lo señala a la izquierda y el separador debajo (piezas de ``UiSkin``). ``enabled`` en False lo deja
    visible pero muy tenue y no se puede elegir.
    '''

    TEXT_SIZE : int = 30
    POINTER_GAP : int = 14          # px entre las púas del diapasón y el texto
    UNDERLINE : float = 1.5         # ancho del separador, en múltiplos del ancho del texto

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

    def draw(self, renderer : Renderer, text : TextCache, skin : UiSkin, focused : bool) -> None:
        active = focused and self.enabled
        color = Config.UI_TEXT if active else Config.UI_TEXT_DIM
        width, height = text.measure(self.label, self.TEXT_SIZE)
        alpha = 255 if self.enabled else 110
        center = Vector2(self.rect.center)
        text.draw(renderer, self.label, Vector2(center.x, center.y - height / 2 - 2), self.TEXT_SIZE, (*color, alpha), "center")
        if active:
            skin.pointer(renderer, Vector2(center.x - width / 2 - self.POINTER_GAP, center.y + 1))
            skin.divider(renderer, Vector2(center.x, center.y + height / 2 + 4), round(width * self.UNDERLINE), alpha=200)
