from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.scenes.menu_backdrop import IllustratedBackdrop, MenuBackdrop
from distortium.scenes.menu_scene import MenuScene
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.key_hint import KeyHint, MenuHints
from distortium.ui.menu import Menu


class GameOverScene(MenuScene):
    '''La derrota en el modo historia: el profesor cedió a la niebla. Reintentar vuelve al checkpoint con
    un fundido pálido corto (``GameFlow.retry_from_game_over``); Menú (o Esc) vuelve al menú principal.

    La abre ``GameOverPolicy`` (la ``DeathPolicy`` de la historia). De fondo, el profesor que se deshace en la
    niebla, con la niebla densa encima (``IllustratedBackdrop.game_over``), y el panel con "Derrota" en rojo.
    '''

    SUBTITLE : str = "El profesor cedió a la niebla"
    CARD_SIZE : tuple[int, int] = (560, 330)
    BUTTON_SIZE : tuple[int, int] = (260, 50)

    @override
    def build_backdrop(self) -> MenuBackdrop:
        return IllustratedBackdrop.game_over(self.flow.assets)

    @override
    def enter(self) -> None:
        self.flow.music.duck()          # la música baja mientras dura la derrota

    @override
    def exit(self) -> None:
        self.flow.music.restore()

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        card = self.card
        return Menu.column([
            Button("Reintentar", flow.retry_from_game_over),
            Button("Menú", flow.main_menu),
        ], Vector2(card.centerx, card.top + 226), size=self.BUTTON_SIZE, gap=10, on_back=flow.main_menu)

    @override
    def hints(self) -> list[KeyHint]:
        return [MenuHints.choose(), MenuHints.accept(), MenuHints.back("menú")]

    @property
    def card(self) -> Rect:
        width, height = self.CARD_SIZE
        return Rect(self.screen.centerx - width // 2, self.screen.centery - height // 2, width, height)

    @override
    def draw_content(self, renderer : Renderer) -> None:
        card = self.card
        self.draw_card(renderer, card)
        self.write(renderer, "Derrota", Vector2(card.centerx, card.top + 22), self.TITLE_SIZE - 12, Config.UI_ACCENT, "center")
        self.draw_divider(renderer, Vector2(card.centerx, card.top + 106), card.width - 120)
        self.write(renderer, self.SUBTITLE, Vector2(card.centerx, card.top + 124), self.BODY_SIZE - 2, Config.UI_TEXT_DIM, "center")
