from __future__ import annotations

from collections.abc import Callable, Sequence

import pygame

from distortium.input.action import Action
from distortium.input.key_bindings import KeyBindings


class InputState:
    '''Estado de las acciones en el paso de simulación actual.

    ``update`` se llama UNA vez por paso fijo (lo hace ``Game``, no las entidades). Compara
    las acciones mantenidas con las del paso anterior para saber cuáles se acaban de
    presionar o soltar. Así cada toque se ve exactamente una vez, aunque un frame tenga
    cero o varios pasos de física.

    ``source`` devuelve el estado del teclado (por defecto ``pygame.key.get_pressed``).
    Es un parámetro para poder simular teclas en pruebas sin ventana.
    '''

    bindings : KeyBindings
    source : Callable[[], Sequence[bool]]
    held : set[Action]
    pressed : set[Action]
    released : set[Action]

    def __init__(
            self,
            bindings : KeyBindings | None = None,
            source : Callable[[], Sequence[bool]] | None = None
        ) -> None:
        self.bindings = bindings if bindings is not None else KeyBindings.default()
        self.source = source if source is not None else pygame.key.get_pressed
        self.held = set()
        self.pressed = set()
        self.released = set()

    def update(self) -> None:
        keys = self.source()
        now = {
            action for action in Action
            if any(keys[key] for key in self.bindings.keys_for(action))
        }
        self.pressed = now - self.held
        self.released = self.held - now
        self.held = now

    def is_held(self, action : Action) -> bool:
        return action in self.held

    def was_pressed(self, action : Action) -> bool:
        return action in self.pressed

    def was_released(self, action : Action) -> bool:
        return action in self.released

    def axis_x(self) -> int:
        '''-1 izquierda, 1 derecha, 0 ninguna o ambas a la vez.'''
        return int(self.is_held(Action.RIGHT)) - int(self.is_held(Action.LEFT))
