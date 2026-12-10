from __future__ import annotations

from typing import override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.scenes.menu_scene import MenuScene
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu


class MainMenuScene(MenuScene):
    '''La pantalla principal: Historia, Desafío y Salir. Esc no hace nada (no hay adónde volver).'''

    HINT = "Flechas o W/S: elegir  ·  Enter, Espacio o Z: aceptar"

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        return Menu.column([
            Button("Historia", flow.start_story),
            Button("Desafío", flow.challenge_select),
            Button("Salir", flow.quit),
        ], Vector2(self.screen.centerx, 440))

    @override
    def draw_content(self, renderer : Renderer) -> None:
        self.write(renderer, "DISTORTIUM", Vector2(self.screen.centerx, 150), self.TITLE_SIZE, Config.UI_TEXT, "center")
