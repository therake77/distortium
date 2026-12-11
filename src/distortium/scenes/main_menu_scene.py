from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.scenes.menu_backdrop import AmbientBackdrop, MenuBackdrop
from distortium.scenes.menu_scene import MenuScene
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu


class MainMenuScene(MenuScene):
    '''La pantalla principal: Historia, Desafío y Salir, en una tarjeta con el título y el epígrafe sobre
    la niebla y las motas del menú (``AmbientBackdrop.title``). Esc no hace nada (no hay adónde volver).'''

    HINT = "Flechas o W/S: elegir  ·  Enter, Espacio o Z: aceptar"
    EPIGRAPH : str = "«El sonido verdadero resuena; lo falso se deshace en niebla.»"
    CARD_SIZE : tuple[int, int] = (680, 470)
    BUTTON_SIZE : tuple[int, int] = (260, 52)
    EPIGRAPH_SIZE : int = 22

    @override
    def build_backdrop(self) -> MenuBackdrop:
        return AmbientBackdrop.title(self.flow.assets)

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        card = self.card
        return Menu.column([
            Button("Historia", flow.start_story),
            Button("Desafío", flow.challenge_select),
            Button("Salir", flow.quit),
        ], Vector2(card.centerx, card.top + 320), size=self.BUTTON_SIZE, gap=16)

    @property
    def card(self) -> Rect:
        width, height = self.CARD_SIZE
        return Rect(self.screen.centerx - width // 2, self.screen.centery - height // 2, width, height)

    @override
    def draw_content(self, renderer : Renderer) -> None:
        card = self.card
        self.draw_card(renderer, card)
        center = card.centerx
        self.write(renderer, "DISTORTIUM", Vector2(center, card.top + 42), self.TITLE_SIZE, Config.UI_TEXT, "center")
        renderer.fill_rect(Rect(card.left + 60, card.top + 132, card.width - 120, 2), (*Config.UI_ACCENT, 210))
        self.write(renderer, self.EPIGRAPH, Vector2(center, card.top + 152), self.EPIGRAPH_SIZE, Config.UI_TEXT_DIM, "center")
