from pathlib import Path

import pygame


class Config:
    W_HEIGHT = 720
    W_WIDTH = 1280
    FPS = 60
    START_SCENE = "menu"         # con qué arranca el juego: "menu" (menú principal) o un nivel de LevelRegistry
                                 # ("piso1" | "jefe1"), que se juega directo en modo historia (para desarrollar)
    LEVEL_ORDER : tuple[str, ...] = ("piso1", "piso2", "piso3")     # orden de los pisos (Progression): al completar el último, el final del juego
    RENDER_BACKEND = "pygame"    # "pygame" (software) | "opengl" (GPU, OpenGL 3.3 core)
    TEXTURE_FILTER = "nearest"   # solo OpenGL: "nearest" (pixel art nítido) | "linear" (arte HD, suavizado)
    GL_ERROR_CHECKING = True     # solo OpenGL: PyOpenGL verifica errores tras cada llamada (más lento); False al publicar
    PLAYER_VISUAL = "skeleton"   # aspecto del profesor: "skeleton" (piezas animadas) | "pixel_art" (hoja provisional)

    # Recursos: <raíz del proyecto>/assets (este archivo está en <raíz>/src/distortium/shared)
    ASSETS_DIR : Path = Path(__file__).resolve().parents[3] / "assets"
    ASSET_MARGIN = 2         # px de margen transparente alrededor de cada asset importado (ver temp/arte_y_estetica.md)

    # Transiciones entre escenas (FadeTransition): se cubre la pantalla, se cambia de escena y se descubre
    FADE_COLOR = (0, 0, 0)               # fundido normal (pasar de piso)
    DEATH_FADE_COLOR = (232, 226, 214)   # al morir: el profesor "cede a la niebla" (pálida, como la niebla del piso 1)
    ENDING_FADE_COLOR = (255, 240, 208)  # al vencer a la rana: la luz que se traga el mapa y da paso a la mañana
    ENDING_FADE_OUT_TIME = 0.0           # la pantalla ya llega cubierta: el resplandor de la luna (``BrokenMoonBackdrop``) la cubrió
    ENDING_FADE_HOLD_TIME = 0.35         # s de luz plena con la primera viñeta ya detrás
    ENDING_FADE_IN_TIME = 1.5            # s en que la luz se retira y deja ver la mañana (despacio, como un amanecer)
    FADE_OUT_TIME = 0.4                  # s cubriéndose
    FADE_HOLD_TIME = 0.15                # s con la pantalla cubierta (la escena nueva ya corre detrás)
    FADE_IN_TIME = 0.45                  # s descubriéndose
    DEATH_RETRY_FADE_OUT = 0.25          # reintentar desde el game over: un fundido pálido corto (s cubriéndose,
    DEATH_RETRY_FADE_HOLD = 0.1          # cubierta
    DEATH_RETRY_FADE_IN = 0.35           # y descubriéndose)

    # Menús y registros del modo desafío: niebla oscura, tarjetas con borde y el rojo del aviso del tigre
    # para el foco (la estética de las pantallas de feat/combate-rapido). Colores con alfa: se mezclan.
    UI_FONT : str | None = "fonts/Spectral-Medium.ttf"      # fuente de la interfaz, en assets/; None: la de pygame
    UI_FONT_CJK : str | None = "fonts/NotoSerifSC-proverbios.ttf"   # respaldo para los proverbios (solo esos glifos)
    UI_BACKGROUND = (10, 8, 14)          # fondo de los menús
    UI_GAME_OVER_BACKGROUND = (24, 22, 28)   # el game over es más pálido: el profesor cedió a la niebla
    UI_TEXT = (232, 226, 214)            # hueso: títulos y texto con foco
    UI_TEXT_DIM = (146, 138, 152)        # texto secundario y botones sin foco
    UI_ACCENT = (200, 55, 45)            # rojo: el borde del botón con foco, la línea del título, "Derrota"
    UI_HIGHLIGHT = (242, 206, 116)       # dorado: victoria, récords, el nombre del desafío elegido
    UI_CARD = (18, 15, 24, 235)          # tarjeta que agrupa título y botones
    UI_CARD_BORDER = (68, 58, 76, 230)
    UI_BUTTON = (28, 24, 36, 220)
    UI_BUTTON_FOCUS = (46, 28, 36, 240)
    UI_PAUSE_VEIL = (8, 6, 12, 185)      # velo sobre el juego congelado en la pausa
    VICTORY_BANNER_TIME = 1.5            # s que se ve el cartel de victoria (cubre la pausa antes de pasar de piso)
    TEXT_CACHE_LIMIT = 256               # imágenes de texto guardadas a la vez (TextCache descarta la menos usada)
    RECORDS_PATH : Path | None = None    # registros del desafío (JSON); None: %APPDATA%/distortium/records.json
    RECORDS_RECENT = 10                  # partidas que se guardan por desafío

    # Física
    GRAVITY = 2000.0         # px/s²
    FIXED_DT = 1 / 120       # duración de un paso de física (s)
    MAX_FRAME_TIME = 0.25    # tope de tiempo acumulado por frame, evita la "espiral de la muerte"

    # Movimiento del jugador (game feel)
    PLAYER_RUN_SPEED = 295.0             # px/s (combate-rápido: antes 240)
    PLAYER_GROUND_ACCEL = 3000.0         # px/s²: llega a velocidad máxima en ~0.08 s (casi instantáneo)
    PLAYER_AIR_ACCEL = 2000.0            # px/s²: control en el aire, un poco menos brusco
    PLAYER_JUMP_SPEED = 680.0            # px/s hacia arriba: con GRAVITY = 2000 salta ~115 px
    PLAYER_JUMP_CUT = 0.5                # al soltar saltar mientras sube, la velocidad vertical se multiplica por esto
    PLAYER_FALL_MULTIPLIER = 1.6         # gravedad extra al caer: sube flotando, baja rápido
    PLAYER_COYOTE_TIME = 0.14            # s que se puede saltar después de dejar el suelo
    PLAYER_JUMP_BUFFER_TIME = 0.16       # s que se recuerda un salto apretado antes de tocar el suelo
    PLAYER_CAN_WALL_JUMP = True          # habilidad desbloqueable: deslizar y saltar desde paredes
    PLAYER_WALL_SLIDE_SPEED = 120.0      # px/s: velocidad máxima de caída pegado a una pared
    PLAYER_WALL_JUMP_VELOCITY = (260.0, 620.0)   # (alejándose de la pared, hacia arriba) en px/s
    PLAYER_WALL_JUMP_LOCK = 0.15         # s en que el input horizontal se ignora tras un wall jump
    PLAYER_DROP_THROUGH_TIME = 0.20      # s en que se ignoran las one-way al bajar por ellas
    # Dash: un desplazamiento corto y rápido para ganar distancia (sin invulnerabilidad: no atraviesa golpes)
    PLAYER_DASH_SPEED = 660.0            # px/s durante el dash
    PLAYER_DASH_TIME = 0.15              # s que dura: ~100 px, lo justo para salir del zarpazo del tigre
    PLAYER_DASH_COOLDOWN = 0.32          # s de espera desde que termina un dash hasta poder hacer otro
    PLAYER_AIR_DASHES = 1                # dashes por salto (se recuperan al tocar el suelo)
    PLAYER_DASH_BUFFER = 0.25            # s que se recuerda un dash que no puede salir (cubre anticipación + daño del golpe más lento, 0,19 s)

    # Parry (rebatir): durante la ventana, un ataque que llega se rebate; fallar deja al jugador expuesto
    PARRY_WINDOW = 0.34                  # s de ventana activa
    PARRY_BUFFER = 0.15                  # s que se recuerda un parry apretado mientras el golpe propio todavía daña
    PARRY_RECOVERY_FAIL = 0.28           # s de recuperación si la ventana pasó sin rebatir nada (evita spamear)
    PARRY_RECOVERY_SUCCESS = 0.08        # s de recuperación tras rebatir: casi inmediata, para contraatacar
    PARRY_FRONTAL_ONLY = True            # solo se rebaten ataques que vienen del lado al que mira
    PARRY_LOCKS_ON_GROUND = True         # en el suelo, mientras dura el parry no se mueve ni salta
    PARRY_RECOIL_DISTANCE = 28.0         # px que el impacto de un golpe rebatido empuja al profesor hacia atrás
    PARRY_RECOIL_TIME = 0.12             # s en que recorre esa distancia, frenando (no bloquea el contragolpe)
    PARRY_SOUND = "sounds/parry.mp3"     # suena al rebatir (en assets/)
    PARRY_HEAL = 1                       # vida que devuelve rebatir (``ParryRewards``)
    PARRY_SOUND_VOLUME = 0.5             # el archivo viene muy fuerte (pico al máximo)

    # Vida y daño del jugador
    PLAYER_MAX_HEALTH = 9                # golpes que aguanta (combate-rápido: antes 5)
    PLAYER_INVULNERABILITY = 1.35        # s invulnerable (parpadeando) después de recibir daño
    PLAYER_BLINK_PERIOD = 0.1            # s de cada parpadeo mientras es invulnerable
    LOW_HEALTH_THRESHOLD = 3             # con esta vida o menos, los cuadros de vida del HUD laten en rojo
    HURT_FLASH_TIME = 0.25               # s que se ve el borde rojo de la pantalla al recibir daño
    HURT_FREEZE = 0.06                   # s que se congela el mundo al recibir daño
    HURT_SHAKE = 0.3                     # temblor de cámara al recibir daño (trauma 0..1)

    # Buffers de entrada (``ActionBuffer``): cuánto se recuerda cada acción apretada que todavía no pudo salir.
    # Atacar usa ``WEAPON_BUFFER``, rebatir ``PARRY_BUFFER`` y el dash ``PLAYER_DASH_BUFFER``.
    CHORD_BUFFER = 0.15                  # s que se recuerda el acorde apretado mientras no puede salir
    THROW_BUFFER = 0.15

    # Armonía y acorde perfecto: la Armonía sube al golpear, rebatir y recibir daño; llena, el acorde
    # (``Action.CHORD``) suelta una onda en círculo que golpea todo alrededor
    HARMONY_MAX = 12
    HARMONY_PER_HIT = 1                  # por golpe del diapasón que daña
    HARMONY_PER_PARRY = 3                # por parry exitoso
    HARMONY_PER_HURT = 2                 # por golpe recibido (perder también afina)
    CHORD_DAMAGE = 7
    CHORD_RADIUS = 260.0                 # px desde el centro del profesor
    CHORD_STUN = 1.8                     # s que aturde a lo que daña
    CHORD_SHIELD = 0.8                   # s de invulnerabilidad al lanzarlo (sin parpadeo: no es un golpe recibido)
    TUNED_MELEE_MULTIPLIER = 2           # con el diapasón afinado, los golpes cuerpo a cuerpo hacen el doble

    # Diapasón (arma del jugador): estocada horizontal básica
    WEAPON_DAMAGE = 1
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
    PARRY_BONUS_DAMAGE = 2               # daño extra del golpe que sigue a un parry exitoso (``ParryBonus``)

    # Combo horizontal: barrido, contrabarrido, golpe descendente y estocada final. Con arriba o abajo
    # el ataque es siempre la estocada (``WEAPON_THRUST_*``), sin combo. Los tiempos de cada golpe
    # (anticipación, daño, recuperación) son los de antes x0,8: el combo de combate-rápido, ~20 % más rápido.
    WEAPON_COMBO = ("sweep", "counter_sweep", "slam", "thrust")
    WEAPON_COMBO_WINDOW = 0.50           # s tras terminar un golpe del combo para seguir con el siguiente
    WEAPON_BUFFER = 0.3                  # s que se recuerda un ataque apretado mientras el anterior termina (cubre la recuperación del golpe descendente)
    WEAPON_SWEEP_REACH = 64.0            # barridos: px que el arco pasa del borde delantero de la hitbox
    WEAPON_SWEEP_LINE = 22               # centro de la franja de golpe, desde el borde superior de la hitbox
    WEAPON_SWEEP_WIDTH = 70              # alto de la franja: de encima de la cabeza a los pies
    WEAPON_SWEEP_WINDUP = 0.056
    WEAPON_SWEEP_ACTIVE = 0.072
    WEAPON_SWEEP_RECOVERY = 0.128
    WEAPON_SWEEP_FADE = 0.14             # s que tarda en apagarse el arco tras dibujarse
    WEAPON_SLAM_REACH = 60.0             # golpe descendente: de arriba de la cabeza al suelo, adelante
    WEAPON_SLAM_LINE = 20
    WEAPON_SLAM_WIDTH = 80
    WEAPON_SLAM_WINDUP = 0.095           # más lento: el peso del asta
    WEAPON_SLAM_ACTIVE = 0.08
    WEAPON_SLAM_RECOVERY = 0.16
    WEAPON_SLAM_DAMAGE = 2
    WEAPON_SLAM_FADE = 0.22
    WEAPON_SLAM_SHAKE = 0.16             # temblor al dar contra el suelo (acierte o no)
    WEAPON_FINISH_REACH = 90.0           # estocada final: la de más alcance
    WEAPON_FINISH_WINDUP = 0.064
    WEAPON_FINISH_ACTIVE = 0.08
    WEAPON_FINISH_RECOVERY = 0.17
    WEAPON_FINISH_DAMAGE = 3
    WEAPON_FINISH_LUNGE = 150.0          # px/s hacia adelante mientras daña (un paso de ~15 px)

    # Onda sonora cargada: mantener atacar carga, soltar clava el pomo en el suelo y sale la onda
    WAVE_HOLD_START = 0.16               # s apretando atacar hasta que empieza a cargar (antes es un golpe del combo)
    WAVE_MIN_CHARGE = 0.20               # s de carga para la onda corta (soltar antes cancela)
    WAVE_FULL_CHARGE = 0.55              # s de carga para la onda completa
    WAVE_MOVE_FACTOR = 0.4               # en el suelo, la velocidad se multiplica por esto mientras carga
    WAVE_STAMP_TIME = 0.07               # s desde que suelta hasta que el pomo toca el suelo (sale la onda)
    WAVE_RELEASE_TIME = 0.26             # s que dura el golpe contra el suelo (no puede hacer otra cosa)
    # La onda es un cono de frentes que se expanden desde el pomo: rápidos al nacer, cada vez más lentos
    # y difusos al alejarse (radio = alcance * (1 - e^(-t / WAVE_SPREAD))).
    WAVE_CONE = 60.0                     # grados de abertura del cono
    WAVE_SPREAD = 0.3                    # s: cuánto tarda en frenarse (a los 3 * WAVE_SPREAD s llegó al 95 % del alcance)
    WAVE_FRONT_GAP = 0.055               # s entre un frente y el siguiente
    # Por tramo: corta / completa / afinada (con la resonancia: sale al instante, más grande, y aturde)
    WAVE_DAMAGE = (2, 3, 5)
    WAVE_RANGE = (240.0, 460.0, 560.0)   # px de alcance
    WAVE_FRONTS = (5, 7, 9)              # cuántos frentes salen
    WAVE_STAGGER = (0.0, 0.0, 0.5)       # s que aturde a un jefe (solo la afinada)

    # Resonancia y retroalimentación de los golpes
    RESONANCE_HITS = 4                   # golpes encadenados que afinan el diapasón (un combo entero)
    RESONANCE_WINDOW = 2.4               # s máximos entre golpes para que la cadena siga
    RESONANCE_RADIUS = 80.0              # px de los anillos al afinarse (solo visual)
    RESONANCE_TUNED_TIME = 5.5           # s que el diapasón queda afinado: la próxima onda sale al instante
    HIT_STOP = 0.05                      # s que se congela el mundo al acertar
    HIT_SHAKE = 0.12                     # temblor de cámara al acertar (trauma 0..1)

    CAMERA_ZOOM_EXPLORE = 1.5
    CAMERA_ZOOM_ARENA_MIN = 1.15
    CAMERA_ZOOM_ARENA_MAX = 1.4
    CAMERA_ZOOM_TWEEN = 0.6
    CAMERA_ZOOM_PUNCH_DECAY = 7.0
    CAMERA_ZOOM_FRAME_MARGIN = 160.0
    CAMERA_QUAKE_AMPLITUDE = 7.0
    CAMERA_QUAKE_FREQUENCY = 38.0

    THROW_RANGE = 420.0
    THROW_OUT_TIME = 0.30
    THROW_RETURN_SPEED = 900.0
    THROW_MAX_FLIGHT = 0.80
    THROW_DAMAGE = 1
    THROW_COOLDOWN = 0.25
    THROW_CATCH_RADIUS = 36.0

    STEP_DISTANCE = 96.0

    TUTORIAL_ENABLED = True
    TUTORIAL_SIGNS = False               # además del tutorial interactivo, los carteles del pasillo (tutorial/)
    TUTORIAL_LENGTH = 1800
    TUTORIAL_SKIP_HOLD = 0.8
    TUTORIAL_STEP_PAUSE = 0.45
    TUTORIAL_PULSE_PERIOD = 1.6
    TUTORIAL_MOVE_DISTANCE = 96.0
    TUTORIAL_NOTICE_TIME = 5.0
    TUTORIAL_STAND_X = 640.0
    TUTORIAL_STAND_HEIGHT = 120
    TUTORIAL_STAND_WIDTH = 44
    TUTORIAL_PULSE_RANGE = 620.0
    TUTORIAL_PULSE_DELAY = 0.5
    TUTORIAL_BUDGET = 35.0

    # Sonido. Las notas de la resonancia se generan por código (audio/tone_synth.py); los efectos son
    # archivos de assets/sounds/ (audio/sound_library.py, uno por SoundCue)
    AUDIO_ENABLED = True
    TONE_BASE = 440.0                    # La: la nota del primer golpe
    TONE_VOLUME = 0.25
    SFX_VOLUME = 1.0                     # volumen de los efectos (los WAV ya vienen nivelados entre sí)
    SFX_CHANNELS = 24

    # Música de fondo (audio/music_player.py): un tema en bucle de 0:00 a MUSIC_LOOP_END, con un fundido
    # al volver al principio; la pausa y las viñetas la bajan (ducking)
    MUSIC_TRACK = "soundtrack/The_Unwinding_Staircase.mp3"
    MUSIC_LOOP_END = 159.0               # s: dónde vuelve al principio (antes del final del archivo)
    MUSIC_LOOP_FADE = 1.0                # s de fundido de salida antes de volver al principio
    MUSIC_VOLUME = 0.45
    MUSIC_DUCK_FACTOR = 0.35             # fracción del volumen mientras está bajada

    # Controles: cada acción acepta varias teclas y botones del mouse. Dos esquemas a la vez:
    #   mouse + teclado: A/D mover, W/S apuntar, Espacio saltar, clic izq. atacar, clic der. parry, Shift izq. dash,
    #                    E o clic del medio acorde perfecto
    #   solo teclado:    flechas mover y apuntar, Z saltar, X atacar, C parry, V dash, B acorde perfecto
    # Arriba NO salta: así "arriba + atacar" es la estocada hacia arriba sin saltar.
    KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
    KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
    KEYS_UP = (pygame.K_UP, pygame.K_w)
    KEYS_DOWN = (pygame.K_DOWN, pygame.K_s)
    KEYS_JUMP = (pygame.K_SPACE, pygame.K_z)
    KEYS_PARRY = (pygame.K_c,)
    KEYS_ATTACK = (pygame.K_x,)
    KEYS_DASH = (pygame.K_LSHIFT, pygame.K_v)
    KEYS_CHORD = (pygame.K_e, pygame.K_b)
    KEYS_THROW = (pygame.K_f,)
    # Menús: confirmar con Enter, Espacio o Z (o clic izquierdo sobre un botón); Esc vuelve (en el juego, pausa)
    KEYS_CONFIRM = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_z)
    KEYS_BACK = (pygame.K_ESCAPE,)
    # Botones del mouse: índices de pygame.mouse.get_pressed() (0 izquierdo, 1 medio, 2 derecho)
    MOUSE_LEFT = 0
    MOUSE_MIDDLE = 1
    MOUSE_RIGHT = 2
    MOUSE_ATTACK = (MOUSE_LEFT,)
    MOUSE_PARRY = (MOUSE_RIGHT,)
    MOUSE_CHORD = (MOUSE_MIDDLE,)
    MOUSE_CONFIRM = (MOUSE_LEFT,)
