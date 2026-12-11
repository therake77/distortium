from enum import StrEnum


class ChestEvent(StrEnum):
    '''Lo que el cofre avisa al director de la pelea (y a quien quiera: sonido, efectos).'''
    PHASE_TWO = "phase_two"             # se coronó: aparece el espejo
    LAST_BREATH = "last_breath"         # perdió los ornamentos: queda abierto hasta caer
    DISSOLVED = "dissolved"             # terminó de deshacerse en polvo dorado
    WARNED_PARRY = "warned_parry"       # destelló dorado: lo que viene se puede rebatir (mordida, monedas)
    WARNED_DANGER = "warned_danger"     # destelló rojo: lo que viene hay que esquivarlo (lluvia de gemas)
    GEM_RAIN_STARTED = "gem_rain_started"       # empezó la lluvia de gemas
    GEM_RAIN_ENDED = "gem_rain_ended"           # terminó la lluvia de gemas
    BIT = "bit"                         # la mordida llegó al punto de impacto
    COINS_THROWN = "coins_thrown"       # lanzó las monedas
    COIN_BOUNCED = "coin_bounced"       # una moneda rebotó
    GEM_BROKE = "gem_broke"             # una gema se rompió contra el suelo o el jugador
