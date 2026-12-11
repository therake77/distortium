from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.input.action import Action
from distortium.input.key_bindings import KeyBindings
from distortium.levels.tutorial.tutorial_step import TutorialStep
from distortium.render.renderer import Renderer
from distortium.render.text import TextCache
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.ui.key_hint import HintRow, KeyHint
from distortium.ui.ui_skin import UiSkin
from distortium.world.background.background_layer import BackgroundLayer


class TutorialPrompt(BackgroundLayer):
    '''El cartel del tutorial, una capa del HUD: un panel de la interfaz (``UiSkin.panel``) con el texto del
    paso y, debajo, las teclas y botones del mouse que lo cumplen (``KeyHint``). Abajo, la ayuda para saltar el
    tutorial (Esc mantenido) y su avance.

    Las teclas salen de los ``KeyBindings`` que se le pasan (los mismos de la ``InputState``): si se remapea
    una acción, el cartel cambia solo. ``hint_for`` es el único lugar donde se leen.

    ``show`` pone un paso, ``complete`` lo marca como cumplido (el texto se vuelve dorado mientras llega el
    siguiente) y ``clear`` lo esconde. ``skip_progress`` (0 a 1) lo fija el tutorial mientras se mantiene Esc.
    '''

    TOP : int = 24
    PADDING : tuple[int, int] = (28, 12)
    STEP_SIZE : int = 15
    TEXT_SIZE : int = 24
    DETAIL_SIZE : int = 17
    KEY_SIZE : int = 22
    SKIP_SIZE : int = 16
    SKIP_TEXT : str = "mantener: saltar el tutorial"
    GAP : int = 6                       # entre el texto y las teclas, y entre estas y la ayuda de saltar
    BAR_SIZE : tuple[int, int] = (150, 4)
    FADE_TIME : float = 0.25

    skin : UiSkin
    text : TextCache
    bindings : KeyBindings
    step : TutorialStep | None
    index : int
    total : int
    done : bool
    skip_progress : float
    fade : Timer

    def __init__(self, assets : AssetManager, text : TextCache, bindings : KeyBindings) -> None:
        super().__init__()
        self.skin = UiSkin.shared(assets)
        self.text = text
        self.bindings = bindings
        self.step = None
        self.index = 0
        self.total = 0
        self.done = False
        self.skip_progress = 0.0
        self.fade = Timer(self.FADE_TIME)

    @property
    def visible(self) -> bool:
        return self.step is not None

    @property
    def skip_hint(self) -> KeyHint:
        '''"Esc  mantener: saltar el tutorial", con la tecla de atrás que haya ahora.'''
        return KeyHint.of(self.SKIP_TEXT, self.bindings.keys_for(Action.BACK)[:1])

    def show(self, step : TutorialStep, index : int = 0, total : int = 0) -> None:
        self.step = step
        self.index = index
        self.total = total
        self.done = False
        self.fade.start()

    def complete(self) -> None:
        self.done = True

    def clear(self) -> None:
        self.step = None
        self.index = 0
        self.total = 0
        self.skip_progress = 0.0

    def hint_for(self, action : Action) -> KeyHint:
        '''La ayuda de ``action``, sin texto: su primera tecla y sus botones del mouse, según los ``KeyBindings``.'''
        return KeyHint.of("", self.bindings.keys_for(action)[:2], self.bindings.buttons_for(action))

    def row_for(self, step : TutorialStep) -> HintRow:
        '''Las teclas de ``step``, una ayuda por acción, en una fila.'''
        return HintRow([self.hint_for(action) for action in step.actions], self.KEY_SIZE)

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
        keys = self.row_for(self.step)
        skip = HintRow([self.skip_hint], self.SKIP_SIZE)
        step_label = f"Paso {self.index} / {self.total}" if self.total > 0 else ""
        title = f"✓ {self.step.text}" if self.done else self.step.text
        detail = self.step.detail
        step_size = self.text.measure(step_label, self.STEP_SIZE) if step_label else Vector2(0, 0)
        text_size = self.text.measure(title, self.TEXT_SIZE)
        detail_size = self.text.measure(detail, self.DETAIL_SIZE) if detail else Vector2(0, 0)
        keys_height = round(self.KEY_SIZE * 1.45)
        skip_height = round(self.SKIP_SIZE * 1.45)
        bar_height = self.BAR_SIZE[1] + 4
        pad_x, pad_y = self.PADDING
        width = round(max(step_size.x, text_size.x, detail_size.x, keys.width(self.skin, self.text),
                          skip.width(self.skin, self.text), self.BAR_SIZE[0])) + 2 * pad_x
        height = round(text_size.y) + keys_height + skip_height + bar_height + 3 * self.GAP + 2 * pad_y
        if step_label:
            height += round(step_size.y) + self.GAP // 2
        if detail:
            height += round(detail_size.y) + self.GAP // 2
        card = Rect(round(center - width / 2), self.TOP, width, height)
        self.skin.panel(renderer, card, alpha=alpha)
        border_alpha = round((220 if self.done else 110) * alpha / 255)
        border = (*Config.UI_HIGHLIGHT, border_alpha)
        renderer.fill_rect(Rect(card.left, card.top, card.width, 2), border)
        renderer.fill_rect(Rect(card.left, card.bottom - 2, card.width, 2), border)
        renderer.fill_rect(Rect(card.left, card.top, 2, card.height), border)
        renderer.fill_rect(Rect(card.right - 2, card.top, 2, card.height), border)
        color = Config.UI_HIGHLIGHT if self.done else Config.UI_TEXT
        y = float(card.top + pad_y)
        if step_label:
            self.text.draw(renderer, step_label, Vector2(center, y), self.STEP_SIZE, (*Config.UI_TEXT_DIM, alpha), "center")
            y += step_size.y + self.GAP // 2
        self.text.draw(renderer, title, Vector2(center, y), self.TEXT_SIZE, (*color, alpha), "center")
        y += text_size.y
        if detail:
            y += self.GAP // 2
            self.text.draw(renderer, detail, Vector2(center, y), self.DETAIL_SIZE, (*Config.UI_TEXT_DIM, alpha), "center")
            y += detail_size.y
        y += self.GAP
        keys.draw(renderer, self.skin, self.text, Vector2(center, y + keys_height / 2), color, alpha)
        y += keys_height + self.GAP
        skip.draw(renderer, self.skin, self.text, Vector2(center, y + skip_height / 2), Config.UI_TEXT_DIM, alpha)
        if self.skip_progress > 0:
            bar_width, bar_thickness = self.BAR_SIZE
            top = round(y + skip_height + 4)
            left = round(center - bar_width / 2)
            renderer.fill_rect(Rect(left, top, bar_width, bar_thickness), (*Config.UI_TEXT_DIM, 90))
            renderer.fill_rect(Rect(left, top, round(bar_width * min(1.0, self.skip_progress)), bar_thickness), Config.UI_HIGHLIGHT)
