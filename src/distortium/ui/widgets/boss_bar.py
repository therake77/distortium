from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.bosses.boss_info import BossInfo
from distortium.render.renderer import Color, Renderer
from distortium.render.text import TextCache
from distortium.ui.hud_sprites import HudSprites
from distortium.ui.readouts import BossReadout
from distortium.ui.ui_skin import UiSkin
from distortium.ui.widgets.hud_widget import HudPulse, HudWidget


class BossBar(HudWidget):
    '''La barra del jefe, abajo al centro, mientras hay pelea (``boss``): el nombre y el proverbio (en chino
    si la fuente lo dibuja; si no, su traducción), la barra con sus remates (UI-04), el tramo que
    recuperaría el jefe latiendo en rojo, la línea del tiempo de la fase y la marca de ``threshold``.'''

    BAR : tuple[int, int] = (560, 8)
    OUTLINE : int = 3               # grosor del contorno de la barra (ya está en el marco)
    BOTTOM : int = 30
    MARKER : tuple[int, int] = (2, 18)
    TIMER_GAP : int = 6             # px entre la barra y la línea del tiempo
    TIMER_HEIGHT : int = 2
    CAP_GAP : int = 2               # px entre el marco y cada remate
    NAME_SIZE : int = 22
    PROVERB_SIZE : int = 17

    FULL : Color = (232, 226, 214)
    FILL : Color = (226, 220, 212)
    REGEN : Color = (196, 52, 52)
    GOLD : Color = (242, 206, 116)

    sprites : HudSprites
    skin : UiSkin
    text : TextCache
    pulse : HudPulse
    boss : BossReadout | None
    threshold : float

    def __init__(self, sprites : HudSprites, skin : UiSkin, text : TextCache, pulse : HudPulse) -> None:
        self.sprites = sprites
        self.skin = skin
        self.text = text
        self.pulse = pulse
        self.boss = None
        self.threshold = 0.5

    def show(self, boss : BossReadout, threshold : float) -> None:
        self.boss = boss
        self.threshold = threshold

    @override
    def draw(self, renderer : Renderer) -> None:
        boss = self.boss
        if boss is None:
            return
        fraction = max(0.0, min(1.0, boss.boss_fraction))
        if fraction <= 0:
            return
        width, height = self.BAR
        x = round((renderer.size.x - width) / 2)
        y = round(renderer.size.y - self.BOTTOM - height)
        self._draw_name(renderer, boss.info, x + width / 2, y)
        outline = self.OUTLINE
        renderer.draw(self.sprites.boss_frame, Vector2(x - outline, y - outline))
        self._draw_caps(renderer, Rect(x - outline, y - outline, width + 2 * outline, height + 2 * outline))
        filled = round(width * fraction)
        fill = self.sprites.fill(filled)
        if fill is not None:
            renderer.draw(fill, Vector2(x, y), tint=self.FILL)
        pending = self.sprites.fill(min(width - filled, round(width * boss.pending_fraction)))
        if pending is not None:
            renderer.draw(pending, Vector2(x + filled, y), alpha=self.pulse.alpha(120, 230), tint=self.REGEN)
        left = round(width * max(0.0, min(1.0, boss.timer_fraction)))
        if left > 0:
            renderer.fill_rect(Rect(x, y + height + outline + self.TIMER_GAP, left, self.TIMER_HEIGHT), self.REGEN)
        marker_width, marker_height = self.MARKER
        marker = x + round(width * self.threshold)
        renderer.draw(self.sprites.boss_marker, Vector2(marker - marker_width // 2, y - (marker_height - height) // 2),
                      tint=self.FULL)

    def _draw_caps(self, renderer : Renderer, frame : Rect) -> None:
        '''Los remates abrazan los extremos: ``remate.png`` abre hacia la derecha (va a la izquierda de la
        barra) y el de la derecha es el mismo espejado.'''
        cap = self.skin.bar_cap
        top = frame.centery - cap.get_height() / 2
        renderer.draw(cap, Vector2(frame.left - self.CAP_GAP - cap.get_width(), top))
        renderer.draw(cap, Vector2(frame.right + self.CAP_GAP, top), flip_x=True)

    def _draw_name(self, renderer : Renderer, info : BossInfo, center_x : float, bar_y : int) -> None:
        '''El nombre arriba y, debajo, el proverbio (si la fuente lo dibuja) o su traducción.'''
        subtitle = info.proverb if self.text.renders(info.proverb, self.PROVERB_SIZE) else info.translation
        self.text.draw(renderer, subtitle, Vector2(center_x, bar_y - 32), self.PROVERB_SIZE, self.GOLD, align="center")
        self.text.draw(renderer, info.name, Vector2(center_x, bar_y - 60), self.NAME_SIZE, self.FULL, align="center")
