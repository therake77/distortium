from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.audio.sound_library import SoundLibrary
from distortium.render.renderer import Renderer
from distortium.scenes.menu_scene import MenuScene
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.key_hint import KeyHint, MenuHints
from distortium.ui.menu import Menu


class PauseScene(MenuScene):
    '''La pausa: se apila encima del juego (``SceneManager.push``), que queda congelado y se ve debajo
    tras un velo oscuro, con una tarjeta en el centro. Continuar (o Esc) la saca; Abandonar le pasa la
    decisión al modo de juego (la historia vuelve al menú principal, el desafío a la selección, sin
    guardar el intento). Como no es opaca, su fondo (``MenuScene.build_backdrop``) no pinta nada.'''

    OPAQUE = False
    CARD_SIZE : tuple[int, int] = (380, 270)
    BUTTON_SIZE : tuple[int, int] = (260, 50)

    @override
    def enter(self) -> None:
        self.flow.music.duck()          # la música baja mientras dura la pausa
        SoundLibrary.pause_all()

    @override
    def exit(self) -> None:
        self.flow.music.restore()
        SoundLibrary.resume_all()

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        card = self.card
        return Menu.column([
            Button("Continuar", flow.resume),
            Button("Abandonar", flow.abandon),
        ], Vector2(card.centerx, card.top + 170), size=self.BUTTON_SIZE, gap=10, on_back=flow.resume)

    @override
    def hints(self) -> list[KeyHint]:
        return [MenuHints.choose(), MenuHints.accept(), MenuHints.back("continuar")]

    @property
    def card(self) -> Rect:
        width, height = self.CARD_SIZE
        return Rect(self.screen.centerx - width // 2, self.screen.centery - height // 2, width, height)

    @override
    def draw_content(self, renderer : Renderer) -> None:
        renderer.fill_rect(self.screen, Config.UI_PAUSE_VEIL)
        card = self.card
        self.draw_card(renderer, card)
        self.write(renderer, "Pausa", Vector2(card.centerx, card.top + 26), self.HEADING_SIZE + 10, Config.UI_TEXT, "center")
        self.draw_divider(renderer, Vector2(card.centerx, card.top + 86), card.width - 80)
