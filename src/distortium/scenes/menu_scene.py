from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.scenes.scene import Scene
from distortium.shared.config import Config
from distortium.ui.menu import Menu

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class MenuScene(Scene):
    '''Base de las pantallas de menú (patrón Template Method): lee la entrada, maneja su ``Menu`` y dibuja
    fondo -> ``draw_content`` (lo propio de cada pantalla) -> botones -> ayuda de controles.

    Provisional: fondo liso (``Config.UI_BACKGROUND``), rectángulos y texto con la fuente por defecto. Si
    la escena no es opaca (la pausa) no pinta el fondo: se ve el juego congelado debajo.

    Mientras hay una transición (``input_enabled`` en False) la entrada se limpia y el menú no responde.
    '''

    TITLE_SIZE : int = 72
    HEADING_SIZE : int = 34
    BODY_SIZE : int = 26
    HINT_SIZE : int = 20
    HINT : str = "Flechas o W/S: elegir  ·  Enter, Espacio o Z: aceptar  ·  Esc: volver"

    flow : GameFlow
    menu : Menu

    def __init__(self, flow : GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self.menu = self.build_menu()

    @abstractmethod
    def build_menu(self) -> Menu:
        '''Los botones de la pantalla (se llama al construirla).'''

    @override
    def update(self, dt : float) -> None:
        if not self.input_enabled:
            self.flow.input.clear()
            return
        self.flow.input.update()
        self.menu.update(self.flow.input)

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.reset_view()
        if self.OPAQUE:
            renderer.fill_rect(self.screen, Config.UI_BACKGROUND)
        self.draw_content(renderer)
        self.menu.draw(renderer, self.flow.text)
        if self.HINT:
            self.write(renderer, self.HINT, Vector2(self.screen.centerx, self.screen.bottom - 40), self.HINT_SIZE,
                       Config.UI_TEXT_DIM, "center")

    def draw_content(self, renderer : Renderer) -> None:
        '''Lo que cada pantalla dibuja además de los botones.'''

    # ------------------------------------------------------------------ ayudas

    @property
    def screen(self) -> Rect:
        return Rect(0, 0, round(self.flow.viewport.x), round(self.flow.viewport.y))

    def write(self, renderer : Renderer, text : str, position : Vector2, size : int,
              color : tuple[int, int, int] | None = None, align : str = "left") -> None:
        self.flow.text.draw(renderer, text, position, size, color if color is not None else Config.UI_TEXT, align)


def format_time(seconds : float | None) -> str:
    '''``83.456`` -> ``"1:23.45"``; ``None`` -> ``"—"``.'''
    if seconds is None:
        return "—"
    hundredths = int(round(seconds * 100))
    minutes, rest = divmod(hundredths, 6000)
    return f"{minutes}:{rest // 100:02d}.{rest % 100:02d}"


def format_amount(value : float | None) -> str:
    '''Un número de vida o daño: sin decimales si es entero; ``None`` -> ``"—"``.'''
    if value is None:
        return "—"
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"


def format_percent(fraction : float | None) -> str:
    if fraction is None:
        return "—"
    return f"{round(fraction * 100)} %"
