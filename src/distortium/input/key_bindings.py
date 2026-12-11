from __future__ import annotations

from distortium.input.action import Action
from distortium.shared.config import Config


class KeyBindings:
    '''Qué teclas y botones del mouse disparan cada acción. Para remapear controles solo se cambia esto.

    ``bindings``: teclas de pygame (``pygame.K_*``) por acción.
    ``mouse``: botones del mouse por acción, como índices de ``pygame.mouse.get_pressed()``
    (0 izquierdo, 1 medio, 2 derecho). Una acción puede tener teclas, botones o ambos.
    '''

    bindings : dict[Action, tuple[int, ...]]
    mouse : dict[Action, tuple[int, ...]]

    def __init__(
            self,
            bindings : dict[Action, tuple[int, ...]],
            mouse : dict[Action, tuple[int, ...]] | None = None
        ) -> None:
        # Copias propias: remapear estos controles no afecta a los diccionarios originales
        self.bindings = dict(bindings)
        self.mouse = dict(mouse) if mouse is not None else {}

    @classmethod
    def default(cls) -> KeyBindings:
        '''Los controles definidos en ``Config``.'''
        return cls(
            {
                Action.LEFT: Config.KEYS_LEFT,
                Action.RIGHT: Config.KEYS_RIGHT,
                Action.UP: Config.KEYS_UP,
                Action.DOWN: Config.KEYS_DOWN,
                Action.JUMP: Config.KEYS_JUMP,
                Action.PARRY: Config.KEYS_PARRY,
                Action.ATTACK: Config.KEYS_ATTACK,
                Action.DASH: Config.KEYS_DASH,
                Action.CHORD: Config.KEYS_CHORD,
                Action.THROW: Config.KEYS_THROW,
                Action.CONFIRM: Config.KEYS_CONFIRM,
                Action.BACK: Config.KEYS_BACK,
            },
            {
                Action.PARRY: Config.MOUSE_PARRY,
                Action.ATTACK: Config.MOUSE_ATTACK,
                Action.CHORD: Config.MOUSE_CHORD,
                Action.CONFIRM: Config.MOUSE_CONFIRM,
            },
        )

    def keys_for(self, action : Action) -> tuple[int, ...]:
        return self.bindings.get(action, ())

    def buttons_for(self, action : Action) -> tuple[int, ...]:
        return self.mouse.get(action, ())

    def rebind(self, action : Action, keys : tuple[int, ...]) -> None:
        self.bindings[action] = tuple(keys)

    def rebind_mouse(self, action : Action, buttons : tuple[int, ...]) -> None:
        self.mouse[action] = tuple(buttons)
