from __future__ import annotations

from collections.abc import Callable, Sequence

import pygame
from pygame import Vector2

from distortium.input.action import Action
from distortium.input.key_bindings import KeyBindings


class InputState:
    '''Estado de las acciones en el paso de simulación actual.

    ``update`` se llama UNA vez por paso fijo (lo hace ``Game``, no las entidades). Compara
    las acciones mantenidas con las del paso anterior para saber cuáles se acaban de
    presionar o soltar. Así cada toque se ve exactamente una vez, aunque un frame tenga
    cero o varios pasos de física.

    ``source`` devuelve el estado del teclado (por defecto ``pygame.key.get_pressed``) y
    ``mouse_source`` el de los botones del mouse (por defecto ``pygame.mouse.get_pressed``).
    Son parámetros para poder simular entradas en pruebas sin ventana. Si se simula el teclado
    sin dar ``mouse_source``, el mouse se ignora (así el mouse real no se cuela en una prueba).
    '''

    bindings : KeyBindings
    source : Callable[[], Sequence[bool]]
    mouse_source : Callable[[], Sequence[bool]]
    held : set[Action]
    pressed : set[Action]
    released : set[Action]
    aim_world : Vector2 | None
    mouse_active : bool

    def __init__(
            self,
            bindings : KeyBindings | None = None,
            source : Callable[[], Sequence[bool]] | None = None,
            mouse_source : Callable[[], Sequence[bool]] | None = None
        ) -> None:
        self.bindings = bindings if bindings is not None else KeyBindings.default()
        self.source = source if source is not None else pygame.key.get_pressed
        if mouse_source is not None:
            self.mouse_source = mouse_source
        elif source is None:
            self.mouse_source = pygame.mouse.get_pressed
        else:
            self.mouse_source = lambda: ()
        self.held = set()
        self.pressed = set()
        self.released = set()
        self.aim_world = None
        self.mouse_active = False

    def update(self) -> None:
        keys = self.source()
        buttons = self.mouse_source()
        now = {
            action for action in Action
            if any(keys[key] for key in self.bindings.keys_for(action))
            or any(button < len(buttons) and buttons[button] for button in self.bindings.buttons_for(action))
        }
        self.pressed = now - self.held
        self.released = self.held - now
        self.held = now

    def clear(self) -> None:
        '''Ignora la entrada en este paso: todo lo mantenido cuenta como soltado (transiciones, menús).
        Lo que siga apretado al volver a ``update`` cuenta como recién presionado.'''
        self.released = set(self.held)
        self.pressed = set()
        self.held = set()

    def set_aim(self, world_pos : Vector2 | None) -> None:
        self.aim_world = Vector2(world_pos) if world_pos is not None else None
        self.mouse_active = world_pos is not None

    def clear_aim(self) -> None:
        self.aim_world = None
        self.mouse_active = False

    def is_held(self, action : Action) -> bool:
        return action in self.held

    def was_pressed(self, action : Action) -> bool:
        return action in self.pressed

    def was_released(self, action : Action) -> bool:
        return action in self.released

    def axis_x(self) -> int:
        '''-1 izquierda, 1 derecha, 0 ninguna o ambas a la vez.'''
        return int(self.is_held(Action.RIGHT)) - int(self.is_held(Action.LEFT))
