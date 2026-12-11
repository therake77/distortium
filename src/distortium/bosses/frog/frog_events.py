from enum import StrEnum


class FrogEvent(StrEnum):
    '''Lo que la rana avisa al director de la pelea (y a quien quiera: sonido, efectos).'''
    HIT_LANDED = "hit_landed"           # le dieron un golpe que dañó (el pozo se ensancha)
    TONGUE_PINNED = "tongue_pinned"     # la lengua fue rebatida y quedó clavada como plataforma
    CROAKED = "croaked"                 # empezó a croar: tira del jugador hacia el centro
    COVER_SKY_STARTED = "cover_sky_started"     # saltó a tapar el cielo
    CRASHED_ON_BACK = "crashed_on_back"         # golpeada en el aire: cayó de espaldas
    DIED = "died"                       # llegó a 0: empieza a deshacerse (se abre el cielo)
    DISSOLVED = "dissolved"             # terminó de deshacerse en niebla
    WARNED_PARRY = "warned_parry"       # anillo dorado: la lengua que viene se puede rebatir
    WARNED_DANGER = "warned_danger"     # anillo rojo: el salto que viene hay que esquivarlo
    TONGUE_LASHED = "tongue_lashed"     # sacó la lengua
    SLAMMED = "slammed"                 # cayó aplastando el suelo
    TADPOLES_SPAWNED = "tadpoles_spawned"       # soltó los renacuajos
