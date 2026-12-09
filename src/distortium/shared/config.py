from pathlib import Path

import pygame


class Config:
    W_HEIGHT = 600
    W_WIDTH = 800 
    FPS = 60
    RENDER_BACKEND = "pygame"    # "pygame" (software) | "opengl" (GPU, OpenGL 3.3 core)
    TEXTURE_FILTER = "nearest"   # solo OpenGL: "nearest" (pixel art nítido) | "linear" (arte HD, suavizado)
    GL_ERROR_CHECKING = True     # solo OpenGL: PyOpenGL verifica errores tras cada llamada (más lento); False al publicar

    # Recursos: <raíz del proyecto>/assets (este archivo está en <raíz>/src/distortium/shared)
    ASSETS_DIR : Path = Path(__file__).resolve().parents[3] / "assets"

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

    # Controles: cada acción acepta varias teclas
    KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
    KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
    KEYS_UP = (pygame.K_UP, pygame.K_w)
    KEYS_DOWN = (pygame.K_DOWN, pygame.K_s)
    KEYS_JUMP = (pygame.K_SPACE, pygame.K_z)
    KEYS_DASH = (pygame.K_LSHIFT, pygame.K_c)
    KEYS_ATTACK = (pygame.K_x, pygame.K_j)
