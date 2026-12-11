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

    TOP : int = 30
    PADDING : tuple[int, int] = (30, 14)
    TEXT_SIZE : int = 26
    KEY_SIZE : int = 23
    SKIP_SIZE : int = 17
    SKIP_TEXT : str = "mantener: saltar el tutorial"
    GAP : int = 8                       # entre el texto y las teclas, y entre estas y la ayuda de saltar
    BAR_SIZE : tuple[int, int] = (150, 4)
    FADE_TIME : float = 0.25

    skin : UiSkin
    text : TextCache
    bindings : KeyBindings
    step : TutorialStep | None
    done : bool
    skip_progress : float
    fade : Timer

    def __init__(self, assets : AssetManager, text : TextCache, bindings : KeyBindings) -> None:
        super().__init__()
        self.skin = UiSkin.shared(assets)
        self.text = text
        self.bindings = bindings
        self.step = None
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

    def show(self, step : TutorialStep) -> None:
        self.step = step
        self.done = False
        self.fade.start()

    def complete(self) -> None:
        self.done = True

    def clear(self) -> None:
        self.step = None
        self.skip_progress = 0.0

    def hint_for(self, action : Action) -> KeyHint:
        '''La ayuda de ``action``, sin texto: su primera tecla y sus botones del mouse, según los ``KeyBindings``.'''
        return KeyHint.of("", self.bindings.keys_for(action)[:1], self.bindings.buttons_for(action))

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
        text_size = self.text.measure(self.step.text, self.TEXT_SIZE)
        keys_height = round(self.KEY_SIZE * 1.45)
        skip_height = round(self.SKIP_SIZE * 1.45)
        bar_height = self.BAR_SIZE[1] + 4
        pad_x, pad_y = self.PADDING
        width = round(max(text_size.x, keys.width(self.skin, self.text), skip.width(self.skin, self.text), self.BAR_SIZE[0])) + 2 * pad_x
        height = round(text_size.y) + keys_height + skip_height + bar_height + 3 * self.GAP + 2 * pad_y
        card = Rect(round(center - width / 2), self.TOP, width, height)
        self.skin.panel(renderer, card, alpha=alpha)
        color = Config.UI_HIGHLIGHT if self.done else Config.UI_TEXT
        y = card.top + pad_y
        self.text.draw(renderer, self.step.text, Vector2(center, y), self.TEXT_SIZE, (*color, alpha), "center")
        y += text_size.y + self.GAP
        keys.draw(renderer, self.skin, self.text, Vector2(center, y + keys_height / 2), color, alpha)
        y += keys_height + self.GAP
        skip.draw(renderer, self.skin, self.text, Vector2(center, y + skip_height / 2), Config.UI_TEXT_DIM, alpha)
        if self.skip_progress > 0:
            bar_width, bar_thickness = self.BAR_SIZE
            top = y + skip_height + 4
            left = round(center - bar_width / 2)
            renderer.fill_rect(Rect(left, top, bar_width, bar_thickness), (*Config.UI_TEXT_DIM, 90))
            renderer.fill_rect(Rect(left, top, round(bar_width * min(1.0, self.skip_progress)), bar_thickness), Config.UI_HIGHLIGHT)
