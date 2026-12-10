from distortium.render.renderer import Color


class ChestTuning:
    '''Números de balance del jefe 2 (买椟还珠): tiempos en segundos, distancias en píxeles y velocidades en px/s.'''

    MAX_HEALTH : int = 40
    PHASE_TWO_AT : float = 0.50
    LAST_BREATH_AT : float = 0.15

    HEIGHT : float = 140.0
    BODY_SIZE : tuple[int, int] = (96, 118)
    PEARL_HIT_RADIUS : float = 30.0

    IDLE_TIME : tuple[float, float] = (0.45, 0.85)
    IDLE_TIME_F2 : tuple[float, float] = (0.30, 0.60)
    OPEN_TIME : float = 1.60
    OPEN_TIME_F2 : float = 1.00
    PARRY_STUN : float = 1.50

    BITE_WINDUP : float = 0.55
    BITE_ACTIVE : float = 0.14
    BITE_RECOVER : float = 0.35
    BITE_LUNGE_SPEED : float = 340.0
    BITE_REACH : tuple[int, int] = (110, 96)
    BITE_DAMAGE : int = 1
    BITE_KNOCKBACK : tuple[float, float] = (440.0, 280.0)

    GEM_RAIN_WINDUP : float = 0.45
    GEM_RAIN_TIME : float = 0.85
    GEM_RAIN_COUNT : int = 4
    GEM_RAIN_COUNT_F2 : int = 5
    GEM_SIZE : tuple[int, int] = (30, 30)
    GEM_SPAWN_HEIGHT : float = 360.0
    GEM_FALL_SPEED : float = 440.0
    GEM_DAMAGE : int = 1
    GEM_KNOCKBACK : tuple[float, float] = (260.0, 220.0)

    COIN_COUNT : int = 2
    COIN_COUNT_F2 : int = 3
    COIN_TOSS_TIME : float = 0.70
    COIN_SIZE : tuple[int, int] = (22, 22)
    COIN_SPEED_X : float = 280.0
    COIN_SPEED_Y : float = 420.0
    COIN_GRAVITY_SCALE : float = 0.55
    COIN_BOUNCE_Y : float = 420.0
    COIN_RESTITUTION : float = 0.92
    COIN_LIFETIME : float = 4.20
    COIN_MAX_BOUNCES : int = 6
    COIN_DAMAGE : int = 1
    COIN_KNOCKBACK : tuple[float, float] = (240.0, 200.0)
    COIN_DEFLECT_SPEED : float = 420.0

    PHASE2_TIME : float = 0.80
    MIRROR_SWAP_TIME : float = 4.50
    MIRROR_OPACITY : float = 0.88
    DISSOLVE_TIME : float = 2.00

    TELEGRAPH_GOLD : Color = (242, 206, 116, 245)
    TELEGRAPH_RED : Color = (214, 48, 44, 245)
    PEARL_ACCENT : Color = (0xCF, 0xC8, 0xB8, 230)
