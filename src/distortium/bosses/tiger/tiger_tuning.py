from distortium.render.renderer import Color


class TigerTuning:
    '''Números de balance del jefe 1 (三人成虎), todos juntos para ajustarlos sin buscar en el código.'''

    MAX_HEALTH : int = 40
    PHASE_TWO_AT : float = 0.5
    HURT_FLICKER : float = 0.18

    HEIGHT : float = 190.0
    BODY_SIZE : tuple[int, int] = (136, 140)
    LYING_HURTBOX_HEIGHT : int = 70
    WALK_SPEED : float = 120.0
    STALK_TIME : tuple[float, float] = (0.35, 0.7)

    GLINT_GOLD : Color = (255, 215, 90)
    GLINT_RED : Color = (255, 55, 55)
    GLINT_HALO_RADIUS : int = 16
    GLINT_RAY_RADIUS : int = 18
    GLINT_CORE_RADIUS : int = 6

    SWIPE_RANGE : float = 200.0
    SWIPE_WINDUP : float = 0.45
    SWIPE_ACTIVE : float = 0.14
    SWIPE_RECOVER : float = 0.7
    SWIPE_REACH : tuple[int, int] = (155, 130)
    SWIPE_DAMAGE : int = 1
    SWIPE_KNOCKBACK : tuple[float, float] = (420.0, 320.0)

    CHARGE_MIN_DISTANCE : float = 380.0
    CHARGE_WINDUP : float = 0.6
    CHARGE_SPEED : float = 640.0
    CHARGE_MAX_TIME : float = 1.8
    CHARGE_OVERSHOOT : float = 260.0
    CHARGE_HEIGHT : int = 80
    CHARGE_RECOVER : float = 0.55
    CHARGE_WALL_STUN : float = 1.1
    CHARGE_DAMAGE : int = 1
    CHARGE_KNOCKBACK : tuple[float, float] = (520.0, 360.0)

    POUNCE_WINDUP : float = 0.48
    POUNCE_JUMP_SPEED : float = 950.0
    POUNCE_RECOVER : float = 0.6
    POUNCE_DAMAGE : int = 1
    POUNCE_KNOCKBACK : tuple[float, float] = (460.0, 300.0)
    POUNCE_CHANCE : float = 0.35

    PARRY_STUN : float = 1.7

    RETREAT_JUMP_SPEED : float = 800.0
    COLLAPSE_TIME : float = 0.77
    ROAR_DELAY : float = 0.25
    ROAR_TIME : float = 0.98
    ROAR_PUSH_SPEED : float = 720.0
    ROAR_WAVE_SPEED : float = 1300.0
    PILLAR_RISE_DELAY : float = 0.42
    PILLAR_RISE_TIME : float = 1.26
    PILLAR_STAGGER : float = 0.25

    REGEN_PER_VOICE : float = 0.25
    MIN_VOICES_TO_HEAL : int = 1
    LYING_SWIPE_RANGE : float = 240.0
    LYING_SWIPE_FLOOR_BAND : float = 90.0
    LYING_SWIPE_WINDUP : float = 0.45
    LYING_SWIPE_ACTIVE : float = 0.14
    LYING_SWIPE_RECOVER : float = 0.5
    LYING_SWIPE_COOLDOWN : float = 1.4
    LYING_SWIPE_REACH : tuple[int, int] = (190, 100)

    FIGURE_HEALTH : int = 2
    FIGURE_REST_HEIGHT : float = 68.0
    FIGURE_BODY : tuple[int, int] = (34, 46)
    WAVE_INTERVAL : float = 4.5
    WAVE_RANGE : float = 560.0
    WAVE_FIRST_DELAY : float = 1.2
    WAVE_SPEED : float = 150.0
    WAVE_LIFETIME : float = 5.0
    WAVE_RADIUS : float = 22.0
    WAVE_HIT_RADIUS : float = 16.0
    WAVE_PUSH : tuple[float, float] = (260.0, 160.0)
    WAVE_PUSH_TIME : float = 0.22
    WAVE_DAMAGE : int = 0

    PILLAR_LOWER_TIME : float = 1.3
    RISE_TIME : float = 1.2
    DISSOLVE_TIME : float = 2.6
