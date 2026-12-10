from enum import StrEnum


class FrogEvent(StrEnum):
    '''Eventos emitidos por la rana al director de la pelea.'''

    HIT_LANDED = "hit_landed"
    TONGUE_PARRIED = "tongue_parried"
    CROAKED = "croaked"
    COVER_SKY_STARTED = "cover_sky_started"
    CRASHED_ON_BACK = "crashed_on_back"
    DISSOLVED = "dissolved"
