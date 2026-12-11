from enum import StrEnum


class TigerEvent(StrEnum):
    '''Lo que el tigre avisa al director de la pelea (y a quien quiera: sonido, efectos).'''
    ROARED = "roared"           # soltó la onda de choque del rugido
    DOWN = "down"               # quedó tendido después de rugir: pueden activarse los pilares
    RISEN = "risen"             # terminó de levantarse: vuelve la fase 1
    DISSOLVED = "dissolved"     # terminó de deshacerse en niebla
    WARNED_PARRY = "warned_parry"       # destelló dorado: el golpe que viene se puede rebatir
    WARNED_DANGER = "warned_danger"     # destelló rojo: el golpe que viene hay que esquivarlo
    SWIPED = "swiped"           # el zarpazo llegó al punto de impacto (acierte o no)
    CHARGED = "charged"         # arrancó la embestida
    CRASHED = "crashed"         # la embestida chocó contra la pared
    LANDED = "landed"           # aterrizó de un salto
    PILLARS_RISING = "pillars_rising"   # los pilares empiezan a subir
    CLAW_HIT = "claw_hit"       # el zarpazo dañó al jugador
    WHISPERED = "whispered"     # una figura soltó un susurro
