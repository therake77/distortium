from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, override, runtime_checkable

from pygame import Rect, Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.tutorial.tutorial_sign import TutorialSign
from distortium.ui.ui_skin import UiSkin
from distortium.world.background.background_layer import BackgroundLayer


class TutorialLayer(BackgroundLayer):
    '''Los carteles del tutorial, en el mundo (se mueven con la cámara). Se ve uno a la vez: el último al
    que el profesor llegó (a ``REACH`` px de su centro), hasta que llega al siguiente o se aleja más de
    ``LINGER`` px por delante; los demás se desvanecen. Así hay tiempo para leer sin que dos carteles se
    pisen. No bloquea nada ni pide lograr nada.

    Es una capa del primer plano (``World.foreground``), encima del techo: la agrega el modo de juego
    (``StoryMode.prepare``) a los niveles que la ofrecen (``TeachesControls``). El desafío no la muestra.
    '''

    REACH : float = 260             # px antes del centro de un cartel en que el profesor lo activa
    LINGER : float = 420            # px después del centro en que sigue visible (si no llegó al siguiente)
    FADE_TIME : float = 0.35        # s en aparecer o desvanecerse
    PADDING : tuple[int, int] = (26, 18)
    TITLE_SIZE : int = 24
    LINE_SIZE : int = 18
    TITLE_GAP : int = 14            # px entre el título y la primera línea
    LINE_GAP : int = 10             # px entre línea y línea
    FILL : tuple[int, int, int, int] = (12, 10, 16, 215)

    signs : tuple[TutorialSign, ...]
    player : Entity
    skin : UiSkin
    text : TextCache
    visibility : list[float]        # 0..1 por cartel

    def __init__(self, signs : Sequence[TutorialSign], player : Entity, skin : UiSkin, text : TextCache) -> None:
        self.signs = tuple(signs)
        self.player = player
        self.skin = skin
        self.text = text
        self.visibility = [0.0] * len(self.signs)

    @property
    def active(self) -> int | None:
        '''El índice del cartel que se ve ahora (``None``: ninguno).'''
        x = self.player.center.x
        reached = [index for index, sign in enumerate(self.signs) if x >= sign.x - self.REACH]
        if not reached:
            return None
        index = reached[-1]
        return index if x <= self.signs[index].x + self.LINGER else None

    @override
    def update(self, dt : float) -> None:
        step = dt / self.FADE_TIME
        active = self.active
        for index in range(len(self.signs)):
            target = 1.0 if index == active else 0.0
            current = self.visibility[index]
            self.visibility[index] = min(target, current + step) if target > current else max(target, current - step)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        for sign, visibility in zip(self.signs, self.visibility):
            if visibility > 0:
                self._draw_sign(renderer, sign, camera_offset, round(visibility * 255 / 15) * 15)

    def size(self, sign : TutorialSign) -> tuple[int, int]:
        '''Ancho y alto del panel del cartel.'''
        pad_x, pad_y = self.PADDING
        widths = [self.text.measure(sign.title, self.TITLE_SIZE).x]
        widths += [line.hint.width(self.skin, self.text, self.LINE_SIZE) for line in sign.lines]
        height = self.text.measure(sign.title, self.TITLE_SIZE).y + self.TITLE_GAP
        height += sum(self._line_height() for _ in sign.lines) + self.LINE_GAP * max(0, len(sign.lines) - 1)
        return round(max(widths)) + 2 * pad_x, round(height) + 2 * pad_y

    def _line_height(self) -> float:
        return self.LINE_SIZE * 1.6         # el alto de una tecla (``KeyCap.HEIGHT``) y algo de aire

    def _draw_sign(self, renderer : Renderer, sign : TutorialSign, camera_offset : Vector2, alpha : int) -> None:
        width, height = self.size(sign)
        rect = Rect(round(sign.x - camera_offset.x - width / 2), round(sign.bottom - camera_offset.y - height), width, height)
        renderer.fill_rect(rect, (*self.FILL[:3], self.FILL[3] * alpha // 255))
        self.skin.frame.draw(renderer, rect.inflate(2 * UiSkin.FRAME_OUTSET, 2 * UiSkin.FRAME_OUTSET), alpha=alpha)
        pad_x, pad_y = self.PADDING
        y = rect.top + pad_y
        self.text.draw(renderer, sign.title, Vector2(rect.centerx, y), self.TITLE_SIZE, (*Config.UI_HIGHLIGHT, alpha), "center")
        y += self.text.measure(sign.title, self.TITLE_SIZE).y + self.TITLE_GAP
        for line in sign.lines:
            center = y + self._line_height() / 2
            line.hint.draw(renderer, self.skin, self.text, self.LINE_SIZE, Vector2(rect.left + pad_x, center), line.color, alpha)
            y += self._line_height() + self.LINE_GAP


@runtime_checkable
class TeachesControls(Protocol):
    '''Un nivel que trae su tutorial (``TutorialLayer``) armado, para que el modo de juego decida si lo
    muestra (``StoryMode.prepare``).'''

    tutorial : TutorialLayer
