from __future__ import annotations

from collections.abc import Callable

from pygame import Rect, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.render.renderer import Renderer
from distortium.render.text import TextCache
from distortium.ui.button import Button
from distortium.ui.ui_skin import UiSkin


class Menu:
    '''Una lista vertical de botones con foco, que se maneja con teclado y mouse a la vez.

    - Arriba/abajo (``Action.UP``/``DOWN``: flechas o W/S) mueven el foco, salteando los apagados y dando
      la vuelta.
    - El mouse: al moverse, el foco pasa al botón que tiene debajo. Un clic (``Action.CONFIRM`` con el
      mouse) elige el botón bajo el cursor; un clic fuera de los botones no hace nada.
    - Confirmar con el teclado (Enter, Espacio, Z) elige el botón con foco.
    - ``Action.BACK`` (Esc) llama ``on_back``, si hay.

    Al elegir algo traba la entrada (``InputState.latch``): la tecla o el clic que confirmó no se
    cuela en la escena siguiente como un salto o un ataque.

    Suena (``sounds``): ``UI_MOVE`` cuando el foco cambia de botón o se vuelve atrás, ``UI_ACCEPT`` al elegir.
    '''

    buttons : list[Button]
    focus : int
    on_back : Callable[[], None] | None
    sounds : SoundLibrary
    _pointer : Vector2 | None       # dónde estaba el cursor el paso anterior (para ver si se movió)

    def __init__(
            self,
            buttons : list[Button],
            on_back : Callable[[], None] | None = None,
            sounds : SoundLibrary | None = None
        ) -> None:
        if not buttons:
            raise ValueError("[Menu]: hace falta al menos un botón")
        self.buttons = list(buttons)
        self.on_back = on_back
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.focus = 0
        self._pointer = None
        if not self.buttons[0].enabled:
            self._move(1)

    @classmethod
    def column(
            cls,
            buttons : list[Button],
            center : Vector2,
            size : tuple[int, int] = (360, 64),
            gap : int = 18,
            on_back : Callable[[], None] | None = None
        ) -> Menu:
        '''Ubica los botones en una columna centrada en ``center`` y arma el menú.'''
        width, height = size
        total = len(buttons) * height + (len(buttons) - 1) * gap
        top = center.y - total / 2
        for index, button in enumerate(buttons):
            button.rect = Rect(round(center.x - width / 2), round(top + index * (height + gap)), width, height)
        return cls(buttons, on_back)

    @property
    def focused(self) -> Button:
        return self.buttons[self.focus]

    def update(self, input_state : InputState) -> None:
        previous = self.focus
        if input_state.was_pressed(Action.UP):
            self._move(-1)
        elif input_state.was_pressed(Action.DOWN):
            self._move(1)
        self._hover(input_state.pointer)
        if self.focus != previous:
            self.sounds.play(SoundCue.UI_MOVE)
        if input_state.was_pressed(Action.CONFIRM):
            if input_state.held_by_mouse(Action.CONFIRM):
                target = self._under(input_state.pointer)
            else:
                target = self.focused
            if target is not None and target.enabled:
                input_state.latch()
                self.sounds.play(SoundCue.UI_ACCEPT)
                target.on_press()
                return
        if input_state.was_pressed(Action.BACK) and self.on_back is not None:
            input_state.latch()
            self.sounds.play(SoundCue.UI_MOVE)
            self.on_back()

    def draw(self, renderer : Renderer, text : TextCache, skin : UiSkin) -> None:
        for index, button in enumerate(self.buttons):
            button.draw(renderer, text, skin, index == self.focus)

    # ------------------------------------------------------------------ ayudas

    def _move(self, step : int) -> None:
        '''Mueve el foco ``step`` lugares, salteando los botones apagados (si todos lo están, no se mueve).'''
        count = len(self.buttons)
        index = self.focus
        for _ in range(count):
            index = (index + step) % count
            if self.buttons[index].enabled:
                self.focus = index
                return

    def _hover(self, pointer : Vector2) -> None:
        '''Solo si el cursor se movió: así un mouse quieto no le gana a las flechas.'''
        moved = self._pointer is not None and pointer != self._pointer
        self._pointer = Vector2(pointer)
        if not moved:
            return
        button = self._under(pointer)
        if button is not None and button.enabled:
            self.focus = self.buttons.index(button)

    def _under(self, pointer : Vector2) -> Button | None:
        return next((button for button in self.buttons if button.contains(pointer)), None)
