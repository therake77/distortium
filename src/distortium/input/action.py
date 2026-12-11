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
    DASH = auto()
    CHORD = auto()        # acorde perfecto (con la Armonía llena)
    THROW = auto()        # lanzar el diapasón (boomerang)
    CONFIRM = auto()      # menús: elegir la opción con foco
    BACK = auto()         # menús: volver; en el juego, pausa
