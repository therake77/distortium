from pathlib import Path

import pygame


class Config:
    W_HEIGHT = 720
    W_WIDTH = 1280
    FPS = 60
    START_LEVEL = "piso1"        # escena con la que arranca el juego: ver LevelRegistry ("pasillo" | "piso1")
    RENDER_BACKEND = "pygame"    # "pygame" (software) | "opengl" (GPU, OpenGL 3.3 core)
    TEXTURE_FILTER = "nearest"   # solo OpenGL: "nearest" (pixel art nítido) | "linear" (arte HD, suavizado)
    GL_ERROR_CHECKING = True     # solo OpenGL: PyOpenGL verifica errores tras cada llamada (más lento); False al publicar
    PLAYER_VISUAL = "skeleton"   # aspecto del profesor: "skeleton" (piezas animadas) | "pixel_art" (hoja provisional)

    # Recursos: <raíz del proyecto>/assets (este archivo está en <raíz>/src/distortium/shared)
    ASSETS_DIR : Path = Path(__file__).resolve().parents[3] / "assets"
    ASSET_MARGIN = 2         # px de margen transparente alrededor de cada asset importado (ver temp/estilo_siluetas.md)

    # Física
    GRAVITY = 2000.0         # px/s²
    FIXED_DT = 1 / 120       # duración de un paso de física (s)
    MAX_FRAME_TIME = 0.25    # tope de tiempo acumulado por frame, evita la "espiral de la muerte"

    # Movimiento del jugador (game feel)
    PLAYER_RUN_SPEED = 240.0             # px/s
    PLAYER_GROUND_ACCEL = 3000.0         # px/s²: llega a velocidad máxima en ~0.08 s (casi instantáneo)
    PLAYER_AIR_ACCEL = 2000.0            # px/s²: control en el aire, un poco menos brusco
    PLAYER_JUMP_SPEED = 680.0            # px/s hacia arriba: con GRAVITY = 2000 salta ~115 px
    PLAYER_JUMP_CUT = 0.5                # al soltar saltar mientras sube, la velocidad vertical se multiplica por esto
    PLAYER_FALL_MULTIPLIER = 1.6         # gravedad extra al caer: sube flotando, baja rápido
    PLAYER_COYOTE_TIME = 0.10            # s que se puede saltar después de dejar el suelo
    PLAYER_JUMP_BUFFER_TIME = 0.12       # s que se recuerda un salto apretado antes de tocar el suelo
    PLAYER_CAN_WALL_JUMP = True          # habilidad desbloqueable: deslizar y saltar desde paredes
    PLAYER_WALL_SLIDE_SPEED = 120.0      # px/s: velocidad máxima de caída pegado a una pared
    PLAYER_WALL_JUMP_VELOCITY = (260.0, 620.0)   # (alejándose de la pared, hacia arriba) en px/s
    PLAYER_WALL_JUMP_LOCK = 0.15         # s en que el input horizontal se ignora tras un wall jump
    PLAYER_DROP_THROUGH_TIME = 0.20      # s en que se ignoran las one-way al bajar por ellas

    # Parry (rebatir): durante la ventana, un ataque que llega se rebate; fallar deja al jugador expuesto
    PARRY_WINDOW = 0.18                  # s de ventana activa
    PARRY_RECOVERY_FAIL = 0.40           # s de recuperación si la ventana pasó sin rebatir nada (evita spamear)
    PARRY_RECOVERY_SUCCESS = 0.08        # s de recuperación tras rebatir: casi inmediata, para contraatacar
    PARRY_FRONTAL_ONLY = True            # solo se rebaten ataques que vienen del lado al que mira
    PARRY_LOCKS_ON_GROUND = True         # en el suelo, mientras dura el parry no se mueve ni salta

    # Controles: cada acción acepta varias teclas
    KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
    KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
    KEYS_UP = (pygame.K_UP, pygame.K_w)
    KEYS_DOWN = (pygame.K_DOWN, pygame.K_s)
    KEYS_JUMP = (pygame.K_UP, pygame.K_w, pygame.K_z)
    KEYS_PARRY = (pygame.K_SPACE,)
    KEYS_ATTACK = (pygame.K_x, pygame.K_j)
