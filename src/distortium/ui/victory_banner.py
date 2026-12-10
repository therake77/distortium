from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.boss_info import BossInfo
from distortium.levels.level_events import BossDefeated, LevelEvent, LevelEvents
from distortium.render.renderer import Color, Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.world.background.background_layer import BackgroundLayer

if TYPE_CHECKING:
    from distortium.world.base import World


class VictoryBanner(BackgroundLayer):
    '''El cartel de victoria: una franja oscura a lo ancho de la pantalla con "Resuelto" y quién era el
    jefe (``BossInfo``: nombre, proverbio y traducción). Se desvanece al final.

    Escucha los eventos del nivel (patrón Observer): se muestra con ``BossDefeated``, que emite el
    encuentro (``BossEncounter``) cuando la arena queda despejada, y no el jefe. Suena
    ``SoundCue.VICTORY``. Es una capa del HUD del mundo (``attach``), así que se ve en la historia y en
    el desafío por igual; dura ``Config.VICTORY_BANNER_TIME``, lo que tarda la pausa del encuentro más
    el fundido, y no frena el paso al nivel siguiente ni a los resultados.

    El proverbio solo se escribe si la fuente tiene sus glifos (la provisional de pygame no tiene los
    chinos).
    '''

    TITLE : str = "RESUELTO"
    BAND_HEIGHT : int = 170
    BAND_COLOR : Color = (14, 12, 18, 200)
    FADE_TIME : float = 0.3         # s del desvanecimiento final
    TITLE_SIZE : int = 52
    LINE_SIZES : tuple[int, ...] = (28, 26, 22)

    text : TextCache
    sounds : SoundLibrary
    duration : float
    timer : Timer
    lines : tuple[str, ...]

    def __init__(self, text : TextCache, sounds : SoundLibrary | None = None, duration : float = Config.VICTORY_BANNER_TIME) -> None:
        super().__init__()
        self.text = text
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.duration = duration
        self.timer = Timer(duration)
        self.lines = ()

    @classmethod
    def attach(cls, world : World, events : LevelEvents, text : TextCache, sounds : SoundLibrary | None = None) -> VictoryBanner:
        '''Agrega el cartel al HUD de ``world`` y lo suscribe a ``events``.'''
        banner = cls(text, sounds)
        world.hud.layers.append(banner)
        events.subscribe(banner.on_event)
        return banner

    @property
    def visible(self) -> bool:
        return self.timer.active

    def on_event(self, event : LevelEvent) -> None:
        if isinstance(event, BossDefeated):
            self.show(event.info)

    def show(self, info : BossInfo) -> None:
        proverb = info.proverb if self.text.renders(info.proverb, self.LINE_SIZES[1]) else ""
        self.lines = tuple(line for line in (info.name, proverb, f"«{info.translation}»" if info.translation else "") if line)
        self.timer.start()
        self.sounds.play(SoundCue.VICTORY)

    @override
    def update(self, dt : float) -> None:
        self.timer.update(dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if not self.visible:
            return
        fade = min(1.0, self.timer.remaining / self.FADE_TIME)
        alpha = round(255 * fade)
        if alpha <= 0:
            return
        renderer.reset_view()
        width, height = int(renderer.size.x), int(renderer.size.y)
        top = height // 3 - self.BAND_HEIGHT // 2
        band = self.BAND_COLOR
        renderer.fill_rect(Rect(0, top, width, self.BAND_HEIGHT), (band[0], band[1], band[2], band[3] * alpha // 255))
        center = width / 2
        self.text.draw(renderer, self.TITLE, Vector2(center, top + 18), self.TITLE_SIZE, (*Config.UI_HIGHLIGHT, alpha), "center")
        y = top + 82
        for index, line in enumerate(self.lines):
            size = self.LINE_SIZES[min(index, len(self.LINE_SIZES) - 1)]
            color = Config.UI_TEXT if index == 0 else Config.UI_TEXT_DIM
            self.text.draw(renderer, line, Vector2(center, y), size, (*color, alpha), "center")
            y += size + 4
