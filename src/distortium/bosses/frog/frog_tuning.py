class FrogTuning:
    '''Números de balance del jefe 3 (La Rana en el Pozo, 井底之蛙).'''

    MAX_HEALTH : int = 34
    PHASE_TWO_AT : float = 0.5
    HURT_FLICKER : float = 0.18

    HEIGHT : float = 180.0
    BODY_SIZE : tuple[int, int] = (170, 125)
    ON_BACK_HURTBOX_HEIGHT : int = 86
    IDLE_TIME : tuple[float, float] = (0.32, 0.67)
    HOP_STEP_RANGE : float = 280.0

    TONGUE_WINDUP : float = 0.55
    TONGUE_STRIKE_TIME : float = 0.22
    TONGUE_RETRACT_TIME : float = 0.25
    TONGUE_PIN_TIME : float = 2.0
    TONGUE_LENGTH : float = 340.0
    TONGUE_THICKNESS : float = 26.0
    TONGUE_PLATFORM_THICKNESS : int = 16
    TONGUE_PLATFORM_TILE : int = 8
    TONGUE_DAMAGE : int = 1
    TONGUE_KNOCKBACK : tuple[float, float] = (380.0, 240.0)
    TONGUE_RECOVER : float = 0.5
    TONGUE_MIN_RANGE : float = 120.0
    TONGUE_MAX_RANGE : float = 420.0

    SLAM_WINDUP : float = 0.51
    SLAM_JUMP_SPEED : float = 1040.0
    SLAM_RECOVER : float = 0.65
    SLAM_DAMAGE : int = 1
    SLAM_KNOCKBACK : tuple[float, float] = (460.0, 320.0)
    SLAM_MAX_SPEED_X : float = 900.0

    CROAK_WINDUP : float = 0.42
    CROAK_DURATION : float = 1.25
    CROAK_RECOVER : float = 0.45
    CROAK_PULL_SPEED : float = 320.0
    CROAK_PULL_TIME : float = 0.22
    CROAK_PULL_INTERVAL : float = 0.20
    CROAK_WAVE_SPEED : float = 900.0

    TADPOLE_GROUP_SIZE : int = 3
    TADPOLE_HEALTH : int = 1
    TADPOLE_SIZE : tuple[int, int] = (28, 22)
    TADPOLE_SPEED : float = 155.0
    TADPOLE_HOP_SPEED : float = 420.0
    TADPOLE_HOP_INTERVAL : float = 0.9
    TADPOLE_DAMAGE : int = 1
    TADPOLE_KNOCKBACK : tuple[float, float] = (240.0, 200.0)
    TADPOLE_MAX_ALIVE : int = 6
    TADPOLE_WINDUP : float = 0.42

    COVER_SKY_WINDUP : float = 0.47
    COVER_SKY_JUMP_SPEED : float = 1060.0
    COVER_SKY_HOLD_TIME : float = 1.35
    COVER_SKY_GRAVITY_SCALE : float = 0.22
    COVER_SKY_COOLDOWN : float = 4.5
    ON_BACK_DURATION : float = 2.6

    WELL_INITIAL_OPENING : float = 0.18
    WELL_OPENING_PER_HIT : float = 0.06
    WELL_MAX_OPENING_ALIVE : float = 0.85
    WELL_OPEN_SPEED : float = 0.85
    WELL_CEILING_LIFT : float = 220.0
    WELL_SKY_OPEN_TIME : float = 1.6
    DISSOLVE_TIME : float = 2.4
