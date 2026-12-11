from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.input.action import Action
from distortium.input.key_bindings import KeyBindings
from distortium.levels.tutorial.tutorial_step import TutorialStep
from distortium.render.renderer import Color, Renderer
from distortium.render.text import TextCache
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.world.background.background_layer import BackgroundLayer


@dataclass(frozen=True)
class KeyCap:
    '''Una tecla (``label``) o un botón del mouse (``button``) que se dibuja en el cartel.'''

    label : str | None = None
    button : int | None = None


class TutorialPrompt(BackgroundLayer):
    '''El cartel del tutorial, una capa del HUD: el texto del paso y, debajo, las teclas que lo cumplen
    dibujadas como teclas (``assets/ui/tecla.png``) y los botones del mouse (``raton_*.png``), todo teñido al
    dibujar. Las teclas salen de los ``KeyBindings`` que se le pasan (los mismos de la ``InputState``): si se
    remapea una acción, el cartel cambia solo. Abajo, la ayuda para saltar el tutorial y su avance.

    ``show`` pone un paso, ``complete`` lo marca como cumplido (el texto se vuelve dorado mientras llega el
    siguiente) y ``clear`` lo esconde. ``skip_progress`` (0 a 1) lo fija el tutorial mientras se mantiene Esc.
    '''

    KEY_SIZE : int = 44
    KEY_PADDING : int = 12
    KEY_GAP : int = 8
    GROUP_GAP : int = 26
    TOP : int = 26
    TEXT_SIZE : int = 28
    LABEL_SIZE : int = 20
    HINT_SIZE : int = 18
    BAR_SIZE : tuple[int, int] = (150, 4)
    FADE_TIME : float = 0.25
    CARD_PADDING : int = 18
    CARD : Color = (18, 15, 24, 205)
    LABEL_COLOR : Color = (30, 26, 36)
    CAP_COLOR : Color = (232, 226, 214)
    BUTTONS : ClassVar[dict[int, str]] = {
        Config.MOUSE_LEFT: "ui/raton_izq.png",
        Config.MOUSE_MIDDLE: "ui/raton_medio.png",
        Config.MOUSE_RIGHT: "ui/raton_der.png",
    }
    KEY_IMAGE : str = "ui/tecla.png"
    SHORT_NAMES : ClassVar[dict[str, str]] = {
        "space": "ESPACIO", "left shift": "SHIFT", "right shift": "SHIFT", "left": "IZQ", "right": "DER",
        "up": "ARRIBA", "down": "ABAJO", "escape": "ESC", "return": "ENTER",
    }

    text : TextCache
    bindings : KeyBindings
    step : TutorialStep | None
    done : bool
    skip_progress : float
    fade : Timer
    _key_image : Surface
    _button_images : dict[int, Surface]
    _caps : dict[int, Surface]

    def __init__(self, assets : AssetManager, text : TextCache, bindings : KeyBindings) -> None:
        super().__init__()
        self.text = text
        self.bindings = bindings
        self.step = None
        self.done = False
        self.skip_progress = 0.0
        self.fade = Timer(self.FADE_TIME)
        self._key_image = assets.load_image(self.KEY_IMAGE)
        self._button_images = {button: self._fit_height(assets.load_image(path)) for button, path in self.BUTTONS.items()}
        self._caps = {}

    @property
    def visible(self) -> bool:
        return self.step is not None

    @property
    def hint(self) -> str:
        keys = self.bindings.keys_for(Action.BACK)
        return f"Mantén {self._label(keys[0]) if keys else 'Esc'} para saltar el tutorial"

    def show(self, step : TutorialStep) -> None:
        self.step = step
        self.done = False
        self.fade.start()

    def complete(self) -> None:
        self.done = True

    def clear(self) -> None:
        self.step = None
        self.skip_progress = 0.0

    def caps(self, action : Action) -> list[KeyCap]:
        '''Lo que se dibuja para ``action``: su primera tecla y sus botones del mouse, según los ``KeyBindings``.'''
        keys = self.bindings.keys_for(action)
        caps = [KeyCap(label=self._label(keys[0]))] if keys else []
        return caps + [KeyCap(button=button) for button in self.bindings.buttons_for(action)]

    @override
    def update(self, dt : float) -> None:
        self.fade.update(dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.step is None:
            return
        alpha = round(255 * (1.0 - self.fade.remaining / self.FADE_TIME))
        renderer.reset_view()
        center = renderer.size.x / 2
        groups = [self._row(self.caps(action)) for action in self.step.actions]
        keys_width = sum(width for _, width in groups) + self.GROUP_GAP * (len(groups) - 1)
        text_width = self.text.measure(self.step.text, self.TEXT_SIZE).x
        hint_width = self.text.measure(self.hint, self.HINT_SIZE).x
        width = max(keys_width, text_width, hint_width, self.BAR_SIZE[0]) + 2 * self.CARD_PADDING
        height = self.TEXT_SIZE + self.KEY_SIZE + self.HINT_SIZE + 4 * self.CARD_PADDING // 2 + 14
        card = Rect(round(center - width / 2), self.TOP, round(width), height)
        renderer.fill_rect(card, (*self.CARD[:3], self.CARD[3] * alpha // 255))
        color = Config.UI_HIGHLIGHT if self.done else Config.UI_TEXT
        y = card.top + self.CARD_PADDING // 2
        self.text.draw(renderer, self.step.text, Vector2(center, y), self.TEXT_SIZE, (*color, alpha), "center")
        y += self.TEXT_SIZE + 8
        x = center - keys_width / 2
        for caps, group_width in groups:
            self._draw_row(renderer, caps, Vector2(x, y), alpha)
            x += group_width + self.GROUP_GAP
        y += self.KEY_SIZE + 6
        self.text.draw(renderer, self.hint, Vector2(center, y), self.HINT_SIZE, (*Config.UI_TEXT_DIM, alpha), "center")
        if self.skip_progress > 0:
            bar_width, bar_height = self.BAR_SIZE
            top = y + self.HINT_SIZE + 4
            renderer.fill_rect(Rect(round(center - bar_width / 2), top, bar_width, bar_height), (*Config.UI_TEXT_DIM, 90))
            renderer.fill_rect(Rect(round(center - bar_width / 2), top, round(bar_width * min(1.0, self.skip_progress)), bar_height),
                               Config.UI_HIGHLIGHT)

    def _row(self, caps : list[KeyCap]) -> tuple[list[KeyCap], float]:
        width = sum(self._width(cap) for cap in caps) + self.KEY_GAP * max(0, len(caps) - 1)
        return caps, width

    def _width(self, cap : KeyCap) -> int:
        if cap.button is not None:
            return self._button_images[cap.button].get_width()
        assert cap.label is not None
        return max(self.KEY_SIZE, round(self.text.measure(cap.label, self.LABEL_SIZE).x) + 2 * self.KEY_PADDING)

    def _draw_row(self, renderer : Renderer, caps : list[KeyCap], origin : Vector2, alpha : int) -> None:
        x = origin.x
        for cap in caps:
            width = self._width(cap)
            if cap.button is not None:
                image = self._button_images[cap.button]
                renderer.draw(image, Vector2(round(x), round(origin.y)), alpha=alpha, tint=self.CAP_COLOR)
            else:
                assert cap.label is not None
                renderer.draw(self._cap(width), Vector2(round(x), round(origin.y)), alpha=alpha, tint=self.CAP_COLOR)
                label_height = self.text.measure(cap.label, self.LABEL_SIZE).y
                self.text.draw(renderer, cap.label, Vector2(x + width / 2, origin.y + (self.KEY_SIZE - label_height) / 2),
                               self.LABEL_SIZE, (*self.LABEL_COLOR, alpha), "center")
            x += width + self.KEY_GAP

    def _cap(self, width : int) -> Surface:
        image = self._caps.get(width)
        if image is None:
            image = pygame.transform.smoothscale(self._key_image, (width, self.KEY_SIZE))
            self._caps[width] = image
        return image

    def _fit_height(self, image : Surface) -> Surface:
        width = round(image.get_width() * self.KEY_SIZE / image.get_height())
        return pygame.transform.smoothscale(image, (width, self.KEY_SIZE))

    def _label(self, key : int) -> str:
        name = pygame.key.name(key)
        return self.SHORT_NAMES.get(name, name.upper())
