from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.scenes.menu_backdrop import MenuBackdrop, PlainBackdrop
from distortium.scenes.scene import Scene
from distortium.shared.config import Config
from distortium.ui.key_hint import HintRow, KeyHint, MenuHints
from distortium.ui.menu import Menu
from distortium.ui.ui_skin import UiSkin

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class MenuScene(Scene):
    '''Base de las pantallas de menú (patrón Template Method): lee la entrada, maneja su ``Menu`` y dibuja
    fondo -> ``draw_content`` (lo propio de cada pantalla) -> botones -> ayuda de controles.

    El fondo es un ``MenuBackdrop`` (patrón Strategy, por composición): cada pantalla elige el suyo con
    ``build_backdrop`` (por defecto, liso con ``Config.UI_BACKGROUND``; uno con niebla y partículas es
    ``AmbientBackdrop``). Una escena que no es opaca (la pausa) usa un fondo sin color y se ve el juego
    congelado debajo. ``draw_card`` dibuja el panel con marco que agrupa título y botones, y al pie van las
    ayudas de controles (``hints``, teclas dibujadas con ``KeyHint``). El arte sale de ``UiSkin``.

    Mientras hay una transición (``input_enabled`` en False) la entrada se limpia y el menú no responde,
    pero el fondo sigue animándose.
    '''

    TITLE_SIZE : int = 72
    HEADING_SIZE : int = 32
    BODY_SIZE : int = 23
    HINT_SIZE : int = 18
    HINT_BOTTOM : int = 34                  # px desde el borde de abajo hasta el centro de las ayudas

    flow : GameFlow
    menu : Menu
    backdrop : MenuBackdrop
    skin : UiSkin
    hint_row : HintRow | None

    def __init__(self, flow : GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self.skin = UiSkin.shared(flow.assets)
        self.backdrop = self.build_backdrop()
        self.menu = self.build_menu()
        hints = self.hints()
        self.hint_row = HintRow(hints, self.HINT_SIZE) if hints else None

    @abstractmethod
    def build_menu(self) -> Menu:
        '''Los botones de la pantalla (se llama al construirla).'''

    def hints(self) -> list[KeyHint]:
        '''Las ayudas de controles al pie (se llama al construirla): por defecto elegir, aceptar y volver.'''
        return [MenuHints.choose(), MenuHints.accept(), MenuHints.back()]

    def build_backdrop(self) -> MenuBackdrop:
        '''El fondo de la pantalla (se llama al construirla): liso, o nada si la escena no es opaca.'''
        return PlainBackdrop(Config.UI_BACKGROUND if self.OPAQUE else None)

    @override
    def update(self, dt : float) -> None:
        self.backdrop.update(dt)
        if not self.input_enabled:
            self.flow.input.clear()
            return
        self.flow.input.update()
        self.menu.update(self.flow.input)

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.reset_view()
        self.backdrop.draw(renderer, self.screen)
        self.draw_content(renderer)
        self.menu.draw(renderer, self.flow.text, self.skin)
        if self.hint_row is not None:
            self.hint_row.draw(renderer, self.skin, self.flow.text,
                               Vector2(self.screen.centerx, self.screen.bottom - self.HINT_BOTTOM))

    def draw_content(self, renderer : Renderer) -> None:
        '''Lo que cada pantalla dibuja además de los botones.'''

    # ------------------------------------------------------------------ ayudas

    @property
    def screen(self) -> Rect:
        return Rect(0, 0, round(self.flow.viewport.x), round(self.flow.viewport.y))

    def write(self, renderer : Renderer, text : str, position : Vector2, size : int,
              color : Color | None = None, align : str = "left") -> None:
        self.flow.text.draw(renderer, text, position, size, color if color is not None else Config.UI_TEXT, align)

    def draw_card(self, renderer : Renderer, rect : Rect) -> None:
        '''El panel translúcido con marco que agrupa el contenido de una pantalla.'''
        self.skin.panel(renderer, rect)

    def draw_divider(self, renderer : Renderer, center : Vector2, width : int) -> None:
        self.skin.divider(renderer, center, width)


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
