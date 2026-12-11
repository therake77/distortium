from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.challenges.challenge import Challenge
from distortium.challenges.records import RecordUpdate
from distortium.challenges.run_stats import RunStats
from distortium.render.renderer import Renderer
from distortium.scenes.menu_backdrop import AmbientBackdrop, MenuBackdrop
from distortium.scenes.menu_scene import MenuScene, format_amount, format_percent, format_time
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class ChallengeResultScene(MenuScene):
    '''Fin de un desafío (ganado o perdido): las estadísticas del intento (``RunStats``), los récords que
    batió (``RecordUpdate``) y Reintentar / Volver (a la selección; también con Esc). Título y estadísticas
    van en una tarjeta sobre el ambiente del menú (``AmbientBackdrop.title``).'''

    LABEL_X : int = 620             # las etiquetas terminan aquí; los valores empiezan un poco a la derecha
    LINE : int = 30
    CARD_WIDTH : int = 700

    challenge : Challenge
    stats : RunStats
    update_info : RecordUpdate

    def __init__(self, flow : GameFlow, challenge : Challenge, stats : RunStats, update : RecordUpdate) -> None:
        self.challenge = challenge
        self.stats = stats
        self.update_info = update
        super().__init__(flow)

    @override
    def build_backdrop(self) -> MenuBackdrop:
        return AmbientBackdrop.title(self.flow.assets)

    @override
    def build_menu(self) -> Menu:
        flow = self.flow
        return Menu.column([
            Button("Reintentar", lambda: flow.start_challenge(self.challenge)),
            Button("Volver", flow.challenge_select),
        ], Vector2(self.screen.centerx, 600), size=(320, 52), gap=12, on_back=flow.challenge_select)

    @override
    def draw_content(self, renderer : Renderer) -> None:
        stats = self.stats
        center = self.screen.centerx
        rows = self._rows()
        self.draw_card(renderer, Rect(center - self.CARD_WIDTH // 2, 24, self.CARD_WIDTH, 156 + len(rows) * self.LINE - 8))
        title, color = ("Victoria", Config.UI_HIGHLIGHT) if stats.victory else ("Derrota", Config.UI_ACCENT)
        self.write(renderer, title, Vector2(center, 26), self.TITLE_SIZE - 8, color, "center")
        self.write(renderer, self.challenge.name, Vector2(center, 104), self.BODY_SIZE, Config.UI_TEXT_DIM, "center")
        self.draw_divider(renderer, Vector2(center, 146), self.CARD_WIDTH - 140)
        y = 158
        for label, value, new in rows:
            self.write(renderer, label, Vector2(self.LABEL_X, y), self.BODY_SIZE, Config.UI_TEXT_DIM, "right")
            self.write(renderer, value, Vector2(self.LABEL_X + 24, y), self.BODY_SIZE, Config.UI_HIGHLIGHT if new else Config.UI_TEXT)
            if new:
                self.write(renderer, "¡récord!", Vector2(self.LABEL_X + 260, y), self.BODY_SIZE, Config.UI_HIGHLIGHT)
            y += self.LINE

    def _rows(self) -> list[tuple[str, str, bool]]:
        '''(etiqueta, valor, ¿récord nuevo?) de cada línea.'''
        stats, update = self.stats, self.update_info
        rows = [
            ("Tiempo", format_time(stats.time), update.best_time),
            ("Daño recibido", f"{format_amount(stats.damage_taken)}  ({stats.hits_taken} golpes)", update.least_damage),
        ]
        if not stats.victory:
            rows.append(("Vida del jefe", format_percent(stats.boss_remaining), update.best_progress))
        rows += [
            ("Parries", f"{stats.parries_succeeded} de {stats.parries}  ({format_percent(stats.parry_rate)})", False),
            ("Golpes acertados", str(stats.hits_landed), False),
            ("Daño hecho", format_amount(stats.damage_dealt), False),
            ("Ondas", str(stats.waves), False),
            ("Afinaciones", str(stats.tunings), False),
            ("Dashes", str(stats.dashes), False),
        ]
        for phase, seconds in stats.phase_times.items():
            rows.append((f"Fase: {phase}", format_time(seconds), False))
        return rows
