from pathlib import Path

import pygame


class Config:
    W_HEIGHT = 720
    W_WIDTH = 1280
    FPS = 60
    START_LEVEL = "piso1"        # escena con la que arranca el juego: ver LevelRegistry ("pasillo" | "piso1" | "jefe1")
    START_IN_MENU = True
    LEVEL_ORDER : tuple[str, ...] = ("piso1", "piso2", "piso3")
    RENDER_BACKEND = "pygame"    # "pygame" (software) | "opengl" (GPU, OpenGL 3.3 core)
    TEXTURE_FILTER = "nearest"   # solo OpenGL: "nearest" (pixel art nítido) | "linear" (arte HD, suavizado)
    GL_ERROR_CHECKING = True     # solo OpenGL: PyOpenGL verifica errores tras cada llamada (más lento); False al publicar
    PLAYER_VISUAL = "skeleton"   # aspecto del profesor: "skeleton" (piezas animadas) | "pixel_art" (hoja provisional)

    # Recursos: <raíz del proyecto>/assets (este archivo está en <raíz>/src/distortium/shared)
    ASSETS_DIR : Path = Path(__file__).resolve().parents[3] / "assets"
    ASSET_MARGIN = 2         # px de margen transparente alrededor de cada asset importado (ver temp/estilo_siluetas.md)

    # Transiciones entre escenas (FadeTransition): se cubre la pantalla, se cambia de escena y se descubre
    FADE_COLOR = (0, 0, 0)               # fundido normal (pasar de piso)
    DEATH_FADE_COLOR = (232, 226, 214)   # al morir: el profesor "cede a la niebla" (pálida, como la niebla del piso 1)
    FADE_OUT_TIME = 0.6                  # s cubriéndose
    FADE_HOLD_TIME = 0.25                # s con la pantalla cubierta (la escena nueva ya corre detrás)
    FADE_IN_TIME = 0.7                   # s descubriéndose
    DEATH_RETRY_FADE_OUT = 0.25          # fundido corto al reintentar tras morir
    DEATH_RETRY_FADE_HOLD = 0.1
    DEATH_RETRY_FADE_IN = 0.35

    # Física
    GRAVITY = 2000.0         # px/s²
    FIXED_DT = 1 / 120       # duración de un paso de física (s)
    MAX_FRAME_TIME = 0.25    # tope de tiempo acumulado por frame, evita la "espiral de la muerte"

    # Movimiento del jugador (game feel)
    PLAYER_RUN_SPEED = 270.0             # px/s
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
    PARRY_BUFFER_TIME = 0.15
    PARRY_HEAL = 1                       # vida que devuelve un parry exitoso

    # Esquiva: impulso con invulnerabilidad breve
    DODGE_SPEED = 560.0                  # px/s del impulso horizontal
    DODGE_TIME = 0.25                    # s de impulso
    DODGE_IFRAMES = 0.25                 # s de invulnerabilidad
    DODGE_COOLDOWN = 0.6                 # s desde que arranca hasta poder repetirla

    # Armonía y Acorde perfecto
    TUNED_MELEE_MULTIPLIER = 2           # el primer golpe cuerpo a cuerpo tras afinar (4.ª nota) multiplica su daño
    HARMONY_MAX = 16
    HARMONY_PER_HIT = 1
    HARMONY_PER_PARRY = 3
    HARMONY_PER_HURT = 2
    CHORD_DAMAGE = 6
    CHORD_RADIUS = 220.0
    CHORD_STUN = 1.5
    CHORD_IFRAMES = 0.6
    ATTACK_BUFFER_TIME = 0.15            # s que se recuerda un ataque pulsado durante la recuperación

    # Feedback de victoria y derrota
    VICTORY_BANNER_TIME = 2.0            # s que se ve el cartel al vencer a un jefe
    LOW_HEALTH_THRESHOLD = 2             # vida a partir de la cual los pips laten

    # Vida y daño del jugador
    PLAYER_MAX_HEALTH = 7                # golpes que aguanta
    PLAYER_INVULNERABILITY = 1.0         # s invulnerable (parpadeando) después de recibir daño
    PLAYER_BLINK_PERIOD = 0.1            # s de cada parpadeo mientras es invulnerable

    # Diapasón (arma del jugador): estocada horizontal básica
    WEAPON_DAMAGE = 1
    COMBO_RESET_TIME = 0.35
    COMBO_DAMAGES = (1, 1, 1, 2)
    COMBO_TIMINGS = ((0.04, 0.08, 0.136), (0.04, 0.08, 0.136), (0.048, 0.08, 0.16), (0.056, 0.096, 0.168))
    COMBO_FINISHER_REACH_BONUS = 10.0
    WEAPON_KNOCKBACK = 0.0               # empuje a lo golpeado (los jefes lo ignoran)
    WEAPON_MOVE_FACTOR = 0.35            # en el suelo, la velocidad se multiplica por esto mientras ataca
    WEAPON_THRUST_REACH = 58.0           # px que la punta pasa del borde delantero de la hitbox (alcance de lanza)
    WEAPON_THRUST_WIDTH = 26             # alto del área de golpe
    WEAPON_THRUST_LINE = 15              # px desde el borde superior de la hitbox hasta la línea de la estocada (la mano)
    WEAPON_THRUST_WINDUP = 0.048         # s antes de que la punta dañe
    WEAPON_THRUST_ACTIVE = 0.08          # s en que daña
    WEAPON_THRUST_RECOVERY = 0.16        # s hasta poder volver a atacar
    WEAPON_UP_REACH = 46.0               # estocada arriba: px que la punta pasa por encima de la cabeza
    WEAPON_DOWN_REACH = 28.0             # estocada abajo (en el aire): px que la punta pasa por debajo de los pies
    WEAPON_VERTICAL_WIDTH = 26           # ancho del área de las estocadas arriba y abajo
    WEAPON_DOWN_ACTIVE = 0.22            # s en que daña la estocada abajo (más larga: hay que acertar cayendo)
    WEAPON_TRAIL_TIME = 0.10             # s que tarda en desvanecerse la estela de la estocada (el arma no se ve al atacar)
    WEAPON_TRAIL_DULL_LENGTH = 0.6       # largo de la estela de un golpe que suena opaco, respecto del alcance
    WEAPON_POGO_SPEED = 640.0            # px/s hacia arriba al rebotar con la estocada abajo
    PARRY_BONUS_DAMAGE = 1               # daño extra de la estocada que sigue a un parry exitoso

    # Resonancia y retroalimentación de los golpes
    RESONANCE_HITS = 4
    RESONANCE_TUNED_DURATION = 4.0
    RESONANCE_WINDOW = 1.5               # s máximos entre golpes para que la cadena siga
    RESONANCE_RADIUS = 80.0              # px alrededor del profesor que alcanza la onda
    HIT_STOP = 0.05                      # s que se congela el mundo al acertar
    HIT_SHAKE = 0.12                     # temblor de cámara al acertar (trauma 0..1)

    WAVE_CANCEL_TIME = 0.3
    WAVE_FULL_TIME = 0.9
    WAVE_SHORT_DAMAGE = 1
    WAVE_SHORT_RANGE = 240.0
    WAVE_FULL_DAMAGE = 2
    WAVE_FULL_RANGE = 460.0
    WAVE_TUNED_DAMAGE = 3
    WAVE_TUNED_RANGE = 560.0
    WAVE_TUNED_STUN = 0.5
    WAVE_CONE_HALF_ANGLE = 30.0
    WAVE_CHARGE_MOVE_FACTOR = 0.40
    WAVE_SPEED = 520.0

    # Sonido (generado por código, ver audio/tone_synth.py)
    AUDIO_ENABLED = True
    TONE_BASE = 440.0                    # La: la nota del primer golpe
    TONE_VOLUME = 0.25
    WORLD_DETUNE_CENTS = -50.0
    MUSIC_TRACK = "soundtrack/The_Unwinding_Staircase.mp3"
    MUSIC_LOOP_END = 159.0
    MUSIC_VOLUME = 0.45
    MUSIC_DUCK_FACTOR = 0.35
    MUSIC_LOOP_FADE = 1.0
    TEXT_CACHE_LIMIT = 256

    # Controles: cada acción acepta varias teclas y botones del mouse. Dos esquemas a la vez:
    #   mouse + teclado: A/D mover, W/S apuntar, Espacio saltar, clic izq. atacar, clic der. parry
    #   solo teclado:    flechas mover y apuntar, Z saltar, X atacar, C parry
    # Arriba NO salta: así "arriba + atacar" es la estocada hacia arriba sin saltar.
    KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
    KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
    KEYS_UP = (pygame.K_UP, pygame.K_w)
    KEYS_DOWN = (pygame.K_DOWN, pygame.K_s)
    KEYS_JUMP = (pygame.K_SPACE, pygame.K_z)
    KEYS_PARRY = (pygame.K_c,)
    KEYS_ATTACK = (pygame.K_x,)
    KEYS_DODGE = (pygame.K_LSHIFT, pygame.K_v)
    KEYS_CHORD = (pygame.K_e, pygame.K_b)
    # Botones del mouse: índices de pygame.mouse.get_pressed() (0 izquierdo, 1 medio, 2 derecho)
    MOUSE_LEFT = 0
    MOUSE_MIDDLE = 1
    MOUSE_RIGHT = 2
    MOUSE_ATTACK = (MOUSE_LEFT,)
    MOUSE_PARRY = (MOUSE_RIGHT,)
    MOUSE_CHORD = (MOUSE_MIDDLE,)
