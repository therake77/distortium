from pathlib import Path

import pygame


class Config:
    W_HEIGHT = 720
    W_WIDTH = 1280
    FPS = 60
    START_LEVEL = "piso1"        # escena con la que arranca el juego: ver LevelRegistry ("pasillo" | "piso1" | "jefe1")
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

    # Vida y daño del jugador
    PLAYER_MAX_HEALTH = 5                # golpes que aguanta
    PLAYER_INVULNERABILITY = 1.0         # s invulnerable (parpadeando) después de recibir daño
    PLAYER_BLINK_PERIOD = 0.1            # s de cada parpadeo mientras es invulnerable

    # Diapasón (arma del jugador): estocada horizontal básica
    WEAPON_DAMAGE = 1
    WEAPON_KNOCKBACK = 0.0               # empuje a lo golpeado (los jefes lo ignoran)
    WEAPON_MOVE_FACTOR = 0.35            # en el suelo, la velocidad se multiplica por esto mientras ataca
    WEAPON_THRUST_REACH = 58.0           # px que la punta pasa del borde delantero de la hitbox (alcance de lanza)
    WEAPON_THRUST_WIDTH = 26             # alto del área de golpe
    WEAPON_THRUST_LINE = 15              # px desde el borde superior de la hitbox hasta la línea de la estocada (la mano)
    WEAPON_THRUST_WINDUP = 0.06          # s antes de que la punta dañe
    WEAPON_THRUST_ACTIVE = 0.10          # s en que daña
    WEAPON_THRUST_RECOVERY = 0.20        # s hasta poder volver a atacar
    WEAPON_UP_REACH = 46.0               # estocada arriba: px que la punta pasa por encima de la cabeza
    WEAPON_DOWN_REACH = 28.0             # estocada abajo (en el aire): px que la punta pasa por debajo de los pies
    WEAPON_VERTICAL_WIDTH = 26           # ancho del área de las estocadas arriba y abajo
    WEAPON_DOWN_ACTIVE = 0.22            # s en que daña la estocada abajo (más larga: hay que acertar cayendo)
    WEAPON_POGO_SPEED = 640.0            # px/s hacia arriba al rebotar con la estocada abajo
    PARRY_BONUS_DAMAGE = 1               # daño extra de la estocada que sigue a un parry exitoso

    # Resonancia y retroalimentación de los golpes
    RESONANCE_HITS = 3                   # al golpe número N de una cadena sale la onda
    RESONANCE_WINDOW = 1.5               # s máximos entre golpes para que la cadena siga
    RESONANCE_RADIUS = 80.0              # px alrededor del profesor que alcanza la onda
    RESONANCE_DAMAGE = 1
    HIT_STOP = 0.05                      # s que se congela el mundo al acertar
    HIT_SHAKE = 0.12                     # temblor de cámara al acertar (trauma 0..1)

    # Sonido (generado por código, ver audio/tone_synth.py)
    AUDIO_ENABLED = True
    TONE_BASE = 440.0                    # La: la nota del primer golpe
    TONE_VOLUME = 0.25

    # Controles: cada acción acepta varias teclas
    KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
    KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
    KEYS_UP = (pygame.K_UP, pygame.K_w)
    KEYS_DOWN = (pygame.K_DOWN, pygame.K_s)
    KEYS_JUMP = (pygame.K_UP, pygame.K_w, pygame.K_z)
    KEYS_PARRY = (pygame.K_SPACE,)
    KEYS_ATTACK = (pygame.K_x, pygame.K_j)
