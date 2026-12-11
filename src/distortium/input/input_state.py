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

    El puntero: ``pointer`` es la posición del mouse en la pantalla (de ``pointer_source``, por defecto
    ``pygame.mouse.get_pos`` con el mouse real) y ``view_offset`` dónde está la cámara y ``view_zoom``
    cuánto acerca (la escena los actualiza en cada paso): con los tres, ``pointer_world`` da el punto del mundo
    bajo el cursor.
    ``held_by_mouse`` dice si una acción se mantiene con un botón del mouse (y no con el teclado):
    así se sabe si apuntar con el cursor o con las flechas.

    ``latch`` "traba" lo que está apretado: esas acciones se ignoran hasta que se suelten. Lo usan los
    menús al confirmar, para que el Espacio o la Z que eligen "Historia" no salgan como un salto (ni el
    clic como un ataque) al empezar el nivel.
    '''

    bindings : KeyBindings
    source : Callable[[], Sequence[bool]]
    mouse_source : Callable[[], Sequence[bool]]
    pointer_source : Callable[[], tuple[int, int]] | None
    pointer : Vector2
    view_offset : Vector2
    view_zoom : float
    mouse_held : set[Action]
    held : set[Action]
    pressed : set[Action]
    released : set[Action]
    latched : set[Action]       # se ignoran hasta que se suelten (``latch``)

    def __init__(
            self,
            bindings : KeyBindings | None = None,
            source : Callable[[], Sequence[bool]] | None = None,
            mouse_source : Callable[[], Sequence[bool]] | None = None,
            pointer_source : Callable[[], tuple[int, int]] | None = None
        ) -> None:
        self.bindings = bindings if bindings is not None else KeyBindings.default()
        self.source = source if source is not None else pygame.key.get_pressed
        if mouse_source is not None:
            self.mouse_source = mouse_source
        elif source is None:
            self.mouse_source = pygame.mouse.get_pressed
        else:
            self.mouse_source = lambda: ()
        if pointer_source is not None:
            self.pointer_source = pointer_source
        else:
            self.pointer_source = pygame.mouse.get_pos if source is None else None
        self.pointer = Vector2(0, 0)
        self.view_offset = Vector2(0, 0)
        self.view_zoom = 1.0
        self.mouse_held = set()
        self.held = set()
        self.pressed = set()
        self.released = set()
        self.latched = set()

    def update(self, accumulate : bool = False) -> None:
        '''Lee el estado de este paso. Con ``accumulate`` lo recién presionado y soltado se SUMA a lo del
        paso anterior en vez de reemplazarlo: sirve cuando el paso anterior no se simuló (el mundo estaba
        congelado por un *hit stop*) y nadie llegó a ver esos toques.'''
        previous_pressed, previous_released = self.pressed, self.released
        buttons = self.mouse_source()
        now = self._read(buttons)
        self.latched &= now                 # lo que se soltó deja de estar trabado
        now -= self.latched
        self.mouse_held = {
            action for action in now
            if any(button < len(buttons) and buttons[button] for button in self.bindings.buttons_for(action))
        }
        if self.pointer_source is not None:
            self.pointer = Vector2(self.pointer_source())
        self.pressed = now - self.held
        self.released = self.held - now
        self.held = now
        if accumulate:
            self.pressed |= previous_pressed
            self.released |= previous_released

    def clear(self) -> None:
        '''Ignora la entrada en este paso: todo lo mantenido cuenta como soltado (transiciones, menús).
        Lo que siga apretado al volver a ``update`` cuenta como recién presionado (salvo lo trabado: lo que
        ya se soltó deja de estarlo, así no hace falta un ``update`` para destrabarlo).'''
        if self.latched:
            self.latched &= self._read(self.mouse_source())
        self.released = set(self.held)
        self.pressed = set()
        self.held = set()
        self.mouse_held = set()

    def latch(self) -> None:
        '''Traba todo lo que está apretado ahora (según el último ``update``): no cuenta hasta soltarlo.'''
        self.latched |= self.held
        self.pressed = set()
        self.held = set()
        self.mouse_held = set()

    def _read(self, buttons : Sequence[bool]) -> set[Action]:
        '''Las acciones cuyas teclas o botones están apretados ahora mismo.'''
        keys = self.source()
        return {
            action for action in Action
            if any(keys[key] for key in self.bindings.keys_for(action))
            or any(button < len(buttons) and buttons[button] for button in self.bindings.buttons_for(action))
        }

    def is_held(self, action : Action) -> bool:
        return action in self.held

    def was_pressed(self, action : Action) -> bool:
        return action in self.pressed

    def was_released(self, action : Action) -> bool:
        return action in self.released

    def held_by_mouse(self, action : Action) -> bool:
        return action in self.mouse_held

    def pointer_world(self) -> Vector2:
        '''El punto del mundo bajo el cursor.'''
        return self.pointer / self.view_zoom + self.view_offset

    def axis_x(self) -> int:
        '''-1 izquierda, 1 derecha, 0 ninguna o ambas a la vez.'''
        return int(self.is_held(Action.RIGHT)) - int(self.is_held(Action.LEFT))
