from __future__ import annotations

from typing import override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.scenes.menu_scene import MenuScene
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu


class PauseScene(MenuScene):
    '''La pausa: se apila encima del juego (``SceneManager.push``), que queda congelado y se ve debajo
    tras un velo. Continuar (o Esc) la saca; Abandonar le pasa la decisión al modo de juego (la historia
    vuelve al menú principal, el desafío a la selección, sin guardar el intento).'''

    OPAQUE = False
    HINT = ""

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        return Menu.column([
            Button("Continuar", flow.resume),
            Button("Abandonar", flow.abandon),
        ], Vector2(self.screen.centerx, 400), on_back=flow.resume)

    @override
    def draw_content(self, renderer : Renderer) -> None:
        renderer.fill_rect(self.screen, Config.UI_PAUSE_VEIL)
        self.write(renderer, "Pausa", Vector2(self.screen.centerx, 200), self.TITLE_SIZE, Config.UI_TEXT, "center")
