from enum import StrEnum


class ChestEvent(StrEnum):
    '''Eventos que el cofre avisa al director de la pelea.'''

    PHASE_TWO = "phase_two"
    LAST_BREATH = "last_breath"
    DISSOLVED = "dissolved"
