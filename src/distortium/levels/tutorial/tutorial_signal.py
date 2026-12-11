from enum import StrEnum


class TutorialSignal(StrEnum):
    '''Lo que el jugador hizo y el tutorial entiende: cada paso se completa con una de estas señales.'''
    MOVED = "moved"            # recorrió ``Config.TUTORIAL_MOVE_DISTANCE`` px
    JUMPED = "jumped"
    STRUCK = "struck"          # golpeó al atril
    THROWN = "thrown"          # lanzó el diapasón
    PARRIED = "parried"        # rebatió un pulso
    DASHED = "dashed"
    WAVED = "waved"            # soltó la onda sonora
    CHORDED = "chorded"        # pulsó el acorde perfecto
