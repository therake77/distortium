from enum import Enum, auto


class Action(Enum):
    '''Acciones del juego, independientes de las teclas que las disparan.'''
    LEFT = auto()
    RIGHT = auto()
    UP = auto()
    DOWN = auto()
    JUMP = auto()
    PARRY = auto()
    ATTACK = auto()
    DODGE = auto()
    CHORD = auto()
