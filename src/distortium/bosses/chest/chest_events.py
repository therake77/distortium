from enum import StrEnum


class ChestEvent(StrEnum):
    '''Lo que el cofre avisa al director de la pelea (y a quien quiera: sonido, efectos).'''
    PHASE_TWO = "phase_two"             # se coronó: aparece el espejo
    LAST_BREATH = "last_breath"         # perdió los ornamentos: queda abierto hasta caer
    DISSOLVED = "dissolved"             # terminó de deshacerse en polvo dorado
    WARNED_PARRY = "warned_parry"       # destelló dorado: lo que viene se puede rebatir (mordida, monedas)
    WARNED_DANGER = "warned_danger"     # destelló rojo: lo que viene hay que esquivarlo (lluvia de gemas)
    GEM_RAIN_STARTED = "gem_rain_started"
    GEM_RAIN_ENDED = "gem_rain_ended"
    BIT = "bit"
    COINS_THROWN = "coins_thrown"
    COIN_BOUNCED = "coin_bounced"
    GEM_BROKE = "gem_broke"
