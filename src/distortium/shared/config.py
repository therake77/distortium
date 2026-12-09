class Config:
    W_HEIGHT = 600
    W_WIDTH = 800 
    FPS = 60

    # Física
    GRAVITY = 2000.0         # px/s²
    FIXED_DT = 1 / 120       # duración de un paso de física (s)
    MAX_FRAME_TIME = 0.25    # tope de tiempo acumulado por frame, evita la "espiral de la muerte"
