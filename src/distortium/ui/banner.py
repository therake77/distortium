from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.shared.timer import Timer
from distortium.world.background.background_layer import BackgroundLayer

if TYPE_CHECKING:
    from distortium.world.base import World


class Banner(BackgroundLayer):
    '''Cartel central del HUD: un título grande con líneas de apoyo (victoria sobre un jefe, el tigre que se regenera).'''

    BAND_HEIGHT : int = 150
    BAND_COLOR : Color = (14, 12, 18, 200)
    TITLE_COLOR : Color = (242, 206, 116)
    REGEN_COLOR : Color = (214, 60, 52)
    LINE_COLOR : Color = (232, 226, 214)
    FADE_TIME : float = 0.3

    timer : Timer
    title : str
    lines : tuple[str, ...]
    color : Color

    def __init__(self) -> None:
        self.timer = Timer(0.0)
        self.title = ""
        self.lines = ()
        self.color = self.TITLE_COLOR

    @classmethod
    def of(cls, world : World) -> Banner:
        '''El cartel del HUD de ``world``; lo agrega la primera vez que se pide.'''
        for layer in world.hud.layers:
            if isinstance(layer, Banner):
                return layer
        banner = cls()
        world.hud.layers.append(banner)
        return banner

    @property
    def visible(self) -> bool:
        return self.timer.active

    def show(self, title : str, lines : tuple[str, ...], duration : float, color : Color | None = None) -> None:
        self.title = title
        self.lines = lines
        self.color = color if color is not None else self.TITLE_COLOR
        self.timer.start(duration)

    @override
    def update(self, dt : float) -> None:
        self.timer.update(dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if not self.visible:
            return
        renderer.reset_view()
        fade = min(1.0, self.timer.remaining / self.FADE_TIME)
        alpha = round(255 * fade / 15) * 15
        if alpha <= 0:
            return
        width, height = int(renderer.size.x), int(renderer.size.y)
        top = height // 3 - self.BAND_HEIGHT // 2
        renderer.fill_rect(Rect(0, top, width, self.BAND_HEIGHT), (*self.BAND_COLOR[:3], self.BAND_COLOR[3] * alpha // 255))
        center = Vector2(width / 2, top + 22)
        renderer.draw_text(self.title, center, size=44, color=(*self.color[:3], alpha), align="center")
        for index, line in enumerate(self.lines):
            renderer.draw_text(
                line, Vector2(center.x, top + 84 + index * 26), size=22 if index == 0 else 18,
                color=(*self.LINE_COLOR, alpha), align="center",
            )
