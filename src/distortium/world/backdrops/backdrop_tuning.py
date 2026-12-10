class BackdropTuning:
    '''Parámetros de composición y proporciones para fondos y tiles procedurales.'''

    HORIZON_RATIO: float = 0.62
    FOG_HEIGHT_RATIO: float = 0.22
    DARKNESS_HEIGHT_RATIO: float = 0.40
    FOG_OFFSET_RATIO: float = 0.62

    L4_HEIGHT_RATIO: float = 0.42
    L3_HEIGHT_RATIO: float = 0.50
    L2_HEIGHT_RATIO: float = 0.38
    L0_HEIGHT_RATIO: float = 0.34
    L3_TOP_RATIO: float = 0.30
    L2_BOTTOM_RATIO: float = 0.90

    STAR_PARALLAX: tuple[float, float] = (0.04, 0.04)
    L4_PARALLAX: tuple[float, float] = (0.15, 0.15)
    FOG_PARALLAX_Y: float = 0.15
    L3_PARALLAX: tuple[float, float] = (0.40, 0.40)
    L2_PARALLAX: tuple[float, float] = (0.70, 0.70)
    DARKNESS_PARALLAX_Y: float = 0.60
    L0_PARALLAX: tuple[float, float] = (1.30, 1.00)

    STAR_BAND_RATIO: float = 0.58
    STAR_COUNT_PER_1000_PX: int = 72
    STAR_MIN_ALPHA: int = 90
    STAR_MAX_ALPHA: int = 245

    MIN_STRIP_WIDTH: int = 512
    FLOOR_1_MODULES: int = 8
    FLOOR_2_MODULES: int = 6
    FLOOR_3_SAMPLES: int = 48

    TILE_VARIANTS: int = 2
    TILE_BEVEL_MIN: int = 2
    TILE_BEVEL_DIVISOR: int = 12
    ONE_WAY_HEIGHT_DIVISOR: int = 3
    ONE_WAY_MIN_HEIGHT: int = 8
