from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.challenges.challenge import Challenge, ChallengeCatalog
from distortium.render.renderer import Renderer
from distortium.scenes.menu_backdrop import AmbientBackdrop, MenuBackdrop
from distortium.scenes.menu_scene import MenuScene, format_amount, format_percent, format_time
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu


class ChallengeSelectScene(MenuScene):
    '''Elegir desafío: un botón por cada uno del catálogo (todos disponibles) y Volver. A la derecha, los
    registros del que tiene el foco (``ChallengeRecords``): intentos, victorias, récords y las últimas
    partidas, en una tarjeta. Esc vuelve al menú principal. Mismo ambiente que el menú principal
    (``AmbientBackdrop.title``).'''

    RECENT_SHOWN : int = 5
    PANEL : Rect = Rect(660, 170, 540, 420)

    challenges : tuple[Challenge, ...]

    @override
    def build_backdrop(self) -> MenuBackdrop:
        return AmbientBackdrop.title(self.flow.assets)

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        self.challenges = ChallengeCatalog.all()
        buttons = [Button(challenge.name, lambda c=challenge: flow.start_challenge(c)) for challenge in self.challenges]
        buttons.append(Button("Volver", flow.main_menu))
        return Menu.column(buttons, Vector2(340, 390), size=(440, 56), gap=14, on_back=flow.main_menu)

    @override
    def draw_content(self, renderer : Renderer) -> None:
        self.write(renderer, "Desafío", Vector2(self.screen.centerx, 40), self.TITLE_SIZE, Config.UI_TEXT, "center")
        self.draw_divider(renderer, Vector2(self.screen.centerx, 138), 520)
        if self.menu.focus < len(self.challenges):
            self._draw_records(renderer, self.challenges[self.menu.focus])

    def _draw_records(self, renderer : Renderer, challenge : Challenge) -> None:
        panel = self.PANEL
        self.draw_card(renderer, panel)
        record = self.flow.records.get(challenge.id)
        x, y = panel.left + 28, panel.top + 24
        self.write(renderer, challenge.name, Vector2(x, y), self.HEADING_SIZE, Config.UI_HIGHLIGHT)
        y += 56
        lines = [
            f"Intentos: {record.attempts}     Victorias: {record.victories}",
            f"Mejor tiempo: {format_time(record.best_time)}",
            f"Menor daño recibido: {format_amount(record.least_damage)}",
            f"Mejor derrota: al jefe le quedó {format_percent(record.best_progress)}",
        ]
        for line in lines:
            self.write(renderer, line, Vector2(x, y), self.BODY_SIZE)
            y += 36
        y += 14
        self.write(renderer, "Últimas partidas", Vector2(x, y), self.BODY_SIZE, Config.UI_TEXT_DIM)
        y += 36
        recent = record.recent[-self.RECENT_SHOWN:]
        if not recent:
            self.write(renderer, "Todavía no hay partidas.", Vector2(x, y), self.BODY_SIZE, Config.UI_TEXT_DIM)
        for run in reversed(recent):
            if run.victory:
                line = f"Victoria   {format_time(run.time)}   daño {format_amount(run.damage_taken)}"
            else:
                line = f"Derrota    {format_time(run.time)}   jefe {format_percent(run.boss_remaining)}"
            self.write(renderer, line, Vector2(x, y), self.BODY_SIZE, Config.UI_TEXT if run.victory else Config.UI_TEXT_DIM)
            y += 32
