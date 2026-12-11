from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.render.text import TextCache
from distortium.ui.hud_sprites import HudSprites
from distortium.ui.readouts import BossReadout, PlayerReadout, ProfessorReadout
from distortium.ui.ui_skin import Icon, UiSkin
from distortium.ui.widgets.boss_bar import BossBar
from distortium.ui.widgets.hud_widget import HudPulse, HudWidget
from distortium.ui.widgets.player_widgets import (
    DashIndicator, HarmonyGauge, HealthRow, HudBackdrop, HurtVignette, ResonanceStaff, WaveGauge,
)
from distortium.world.background.background_layer import BackgroundLayer

if TYPE_CHECKING:
    from distortium.entities.player import Player
    from distortium.shared.asset_manager import AssetManager

__all__ = ["BossReadout", "Hud", "PlayerReadout", "ProfessorReadout"]


class Hud(BackgroundLayer):
    '''El HUD del juego, en coordenadas de pantalla (ignora la cámara). Es un Composite: una capa de
    ``World.hud`` que agrupa ``HudWidget`` y los dibuja en orden. No sabe dibujar nada por sí mismo.

    Arriba a la izquierda, sobre una sombra suave (``HudBackdrop``), lo del profesor (``PlayerReadout``), de
    arriba abajo:

    - ``HealthRow``: la vida, un diapasón por punto;
    - ``ResonanceStaff``: las cuatro notas de la resonancia en un pentagrama;
    - ``DashIndicator``: el dash, a la derecha de la vida;
    - ``HarmonyGauge``: la Armonía, con la tecla del acorde cuando está llena;
    - ``WaveGauge``: la carga de la onda, solo mientras se carga.

    Abajo, ``BossBar`` si hay pelea (se conecta con ``show_boss``). Encima de todo, ``HurtVignette``: el
    borde rojo al recibir daño. Los widgets laten juntos (``HudPulse``) y el arte sale de ``UiSkin`` y
    ``HudSprites``; el texto, de ``TextCache``.
    '''

    MARGIN : int = 24
    ROW_GAP : int = 12              # px entre una fila y la siguiente
    DASH_GAP : int = 16             # px entre el último diapasón de la vida y el icono del dash
    PULSE : float = 0.6             # s de un latido

    player : PlayerReadout
    pulse : HudPulse
    health : HealthRow
    staff : ResonanceStaff
    harmony : HarmonyGauge
    dash : DashIndicator
    wave : WaveGauge
    boss_bar : BossBar
    hurt : HurtVignette
    widgets : list[HudWidget]

    def __init__(self, player : PlayerReadout, sprites : HudSprites, skin : UiSkin, text : TextCache) -> None:
        self.player = player
        self.pulse = HudPulse(self.PULSE)
        x = self.MARGIN
        y = float(self.MARGIN)
        self.health = HealthRow(player, skin, self.pulse, Vector2(x, y))
        y += self.health.height + self.ROW_GAP
        self.staff = ResonanceStaff(player, skin, Vector2(x, y))
        y += self.staff.height + self.ROW_GAP
        self.harmony = HarmonyGauge(player, skin, text, self.pulse, Vector2(x, y))
        dash_icon = skin.icons[Icon.DASH]
        self.dash = DashIndicator(player, skin, Vector2(x + self.health.width + self.DASH_GAP,
                                                        self.MARGIN + (self.health.height - dash_icon.get_height()) / 2))
        y += self.harmony.height + self.ROW_GAP
        self.wave = WaveGauge(player, skin, Vector2(x, y))
        self.boss_bar = BossBar(sprites, skin, text, self.pulse)
        self.hurt = HurtVignette(player, skin)
        self.widgets = [HudBackdrop(skin), self.health, self.staff, self.harmony, self.dash, self.wave, self.boss_bar, self.hurt]

    @classmethod
    def for_player(cls, player : Player, assets : AssetManager) -> Hud:
        '''El HUD de un nivel: lee a ``player`` (``ProfessorReadout``), con el arte de ``assets/ui/`` y la
        fuente de ``Config.UI_FONT``. Sin pelea hasta ``show_boss``.'''
        return cls(ProfessorReadout(player), HudSprites.load(assets), UiSkin.shared(assets), TextCache.from_config())

    @property
    def boss(self) -> BossReadout | None:
        return self.boss_bar.boss

    @property
    def threshold(self) -> float:
        return self.boss_bar.threshold

    def show_boss(self, boss : BossReadout, threshold : float = 0.5) -> None:
        '''Empezó una pelea: muestra su barra, con la marca en ``threshold`` (donde cambia de fase).'''
        self.boss_bar.show(boss, threshold)

    @override
    def update(self, dt : float) -> None:
        self.pulse.update(dt)
        for widget in self.widgets:
            widget.update(dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        for widget in self.widgets:
            widget.draw(renderer)
