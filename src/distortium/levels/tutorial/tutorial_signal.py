from enum import StrEnum


class TutorialSignal(StrEnum):
    '''Lo que el jugador hizo y el tutorial entiende: cada paso se completa con una de estas señales.'''
    MOVED = "moved"
    JUMPED = "jumped"
    STRUCK = "struck"
    THROWN = "thrown"
    PARRIED = "parried"
    DASHED = "dashed"
    WAVED = "waved"
    CHORDED = "chorded"
