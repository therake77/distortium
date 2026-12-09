from __future__ import annotations

from distortium.input.action import Action
from distortium.shared.config import Config


class KeyBindings:
    '''Qué teclas disparan cada acción. Para remapear controles solo se cambia esto.'''

    bindings : dict[Action, tuple[int, ...]]

    def __init__(self, bindings : dict[Action, tuple[int, ...]]) -> None:
        # Copia propia: remapear estas teclas no afecta al diccionario original
        self.bindings = dict(bindings)

    @classmethod
    def default(cls) -> KeyBindings:
        '''Las teclas definidas en ``Config``.'''
        return cls({
            Action.LEFT: Config.KEYS_LEFT,
            Action.RIGHT: Config.KEYS_RIGHT,
            Action.UP: Config.KEYS_UP,
            Action.DOWN: Config.KEYS_DOWN,
            Action.JUMP: Config.KEYS_JUMP,
            Action.PARRY: Config.KEYS_PARRY,
            Action.ATTACK: Config.KEYS_ATTACK,
        })

    def keys_for(self, action : Action) -> tuple[int, ...]:
        return self.bindings.get(action, ())

    def rebind(self, action : Action, keys : tuple[int, ...]) -> None:
        self.bindings[action] = tuple(keys)
