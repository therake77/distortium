from __future__ import annotations

from typing import override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.scenes.menu_backdrop import IllustratedBackdrop, MenuBackdrop
from distortium.scenes.menu_scene import MenuScene
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.key_hint import KeyHint, MenuHints
from distortium.ui.menu import Menu


class MainMenuScene(MenuScene):
    '''La pantalla principal: Historia, Desafío y Salir en una columna a la izquierda, bajo el logo (UI-01) y
    el epígrafe, sobre el pasillo ilustrado con la niebla y las motas del menú (``IllustratedBackdrop.title``): la
    columna va sobre el tercio oscuro de la ilustración. Esc no hace nada (no hay adónde volver).'''

    EPIGRAPH : str = "«El sonido verdadero resuena; lo falso se deshace en niebla.»"
    COLUMN_X : int = 330            # centro de la columna del título y los botones
    TITLE_Y : int = 150
    BUTTONS_Y : int = 420           # centro de la columna de botones
    BUTTON_SIZE : tuple[int, int] = (300, 52)
    EPIGRAPH_SIZE : int = 20
    DIVIDER_WIDTH : int = 420

    @override
    def build_backdrop(self) -> MenuBackdrop:
        return IllustratedBackdrop.title(self.flow.assets)

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        return Menu.column([
            Button("Historia", flow.start_story),
            Button("Desafío", flow.challenge_select),
            Button("Salir", flow.quit),
        ], Vector2(self.COLUMN_X, self.BUTTONS_Y), size=self.BUTTON_SIZE, gap=10)

    @override
    def hints(self) -> list[KeyHint]:
        return [MenuHints.choose(), MenuHints.accept()]

    @override
    def draw_content(self, renderer : Renderer) -> None:
        x = self.COLUMN_X
        logo = self.skin.logo
        renderer.draw(logo, Vector2(round(x - logo.get_width() / 2), round(self.TITLE_Y + 92 - logo.get_height())))
        self.draw_divider(renderer, Vector2(x, self.TITLE_Y + 104), self.DIVIDER_WIDTH)
        self.write(renderer, self.EPIGRAPH, Vector2(x, self.TITLE_Y + 124), self.EPIGRAPH_SIZE, Config.UI_TEXT_DIM, "center")
