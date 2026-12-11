from enum import StrEnum


class TigerEvent(StrEnum):
    '''Lo que el tigre avisa al director de la pelea (y a quien quiera: sonido, efectos).'''
    ROARED = "roared"           # soltó la onda de choque del rugido
    DOWN = "down"               # quedó tendido después de rugir: pueden activarse los pilares
    RISEN = "risen"             # terminó de levantarse: vuelve la fase 1
    DISSOLVED = "dissolved"     # terminó de deshacerse en niebla
    WARNED_PARRY = "warned_parry"       # destelló dorado: el golpe que viene se puede rebatir
    WARNED_DANGER = "warned_danger"     # destelló rojo: el golpe que viene hay que esquivarlo
    SWIPED = "swiped"
    CHARGED = "charged"
    CRASHED = "crashed"
    LANDED = "landed"
    PILLARS_RISING = "pillars_rising"
    CLAW_HIT = "claw_hit"
    WHISPERED = "whispered"
