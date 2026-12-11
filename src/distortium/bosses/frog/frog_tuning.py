from distortium.render.renderer import Color


class FrogTuning:
    '''Números de balance del jefe 3 (井底之蛙, la rana en el fondo del pozo), todos juntos para ajustarlos
    sin buscar en el código.

    Tiempos en segundos, distancias en píxeles del mundo, velocidades en px/s. La pelea: lengua (dorada:
    se rebate y queda clavada como plataforma), salto aplastante (rojo: hay que salir de la sombra),
    croar (tira del jugador hacia la rana) y renacuajos. Se pelea sobre los pedazos de la luna rota que
    flotan en el vacío: a medida que baja su vida se agrieta un pedazo (repartidos a lo largo de la pelea), que
    brilla un rato y cae. Al morir, la luna del fondo resplandece y su luz se traga el mapa. En la segunda
    mitad la rana salta a tapar el cielo y, si se la golpea en el aire, cae de espaldas (temp/jefes.md,
    jefe 3).
    '''

    # ------------------------------------------------------------------ rana: vida
    MAX_HEALTH : int = 34
    PHASE_TWO_AT : float = 0.5              # fracción de vida desde la que intenta tapar el cielo
    HURT_FLICKER : float = 0.18             # s que parpadea al recibir un golpe

    # ------------------------------------------------------------------ rana: cuerpo y espera
    HEIGHT : float = 180.0                  # alto en pantalla de la silueta (unas 3 veces el profesor)
    BODY_SIZE : tuple[int, int] = (170, 125)    # hitbox de física y de daño
    ON_BACK_HURTBOX_HEIGHT : int = 86       # de espaldas queda más baja
    IDLE_TIME : tuple[float, float] = (0.32, 0.67)   # pausa entre ataques, al azar en el rango
    BRAKE : float = 2200.0                  # px/s² con que frena en el suelo

    # ------------------------------------------------------------------ ataque: lengua (dorada, se rebate)
    TONGUE_WINDUP : float = 0.55            # anticipación: el anillo dorado en la boca
    TONGUE_STRIKE_TIME : float = 0.22       # s en que la lengua se estira hasta su largo
    TONGUE_RETRACT_TIME : float = 0.25
    TONGUE_PIN_TIME : float = 2.0           # s que queda clavada (y sirve de plataforma) tras rebatirla
    TONGUE_LENGTH : float = 340.0
    TONGUE_THICKNESS : float = 26.0         # grosor del área de golpe y del tramo dibujado
    TONGUE_SEGMENT : int = 96               # largo del tramo de lengua que se repite al dibujarla
    TONGUE_PLATFORM_TILE : int = 8          # px de cada celda de la plataforma one-way que deja clavada
    TONGUE_DAMAGE : int = 1
    TONGUE_KNOCKBACK : tuple[float, float] = (380.0, 240.0)
    TONGUE_RECOVER : float = 0.5            # ventana para castigar después de la lengua
    TONGUE_MAX_RANGE : float = 420.0        # solo la elige si el jugador está a menos de esto

    # ------------------------------------------------------------------ ataque: salto aplastante (rojo)
    SLAM_WINDUP : float = 0.51              # se carga en las patas; el anillo rojo en la boca
    SLAM_JUMP_SPEED : float = 1040.0        # velocidad vertical al despegar
    SLAM_RECOVER : float = 0.65
    SLAM_DAMAGE : int = 1
    SLAM_KNOCKBACK : tuple[float, float] = (460.0, 320.0)
    SLAM_MAX_SPEED_X : float = 1300.0       # tope horizontal del salto de una pieza a otra (también al tapar el cielo)

    # ------------------------------------------------------------------ croar (tira hacia la rana)
    CROAK_WINDUP : float = 0.42
    CROAK_DURATION : float = 1.25           # s que tira del jugador
    CROAK_RECOVER : float = 0.45
    CROAK_PULL_SPEED : float = 320.0        # px/s del tirón hacia la rana
    CROAK_FROG_GAP : float = 36.0           # px que deja entre el jugador y la rana: más cerca ya no tira
    CROAK_EDGE_MARGIN : float = 28.0        # px que deja entre el jugador y el borde de su pieza: el tirón se acorta para no pasarlos (nunca al vacío)
    CROAK_PULL_TIME : float = 0.22          # s que dura cada tirón
    CROAK_PULL_INTERVAL : float = 0.20      # s entre tirones

    # ------------------------------------------------------------------ renacuajos
    TADPOLE_GROUP_SIZE : int = 3            # cuántos salen por invocación
    TADPOLE_SPACING : float = 44.0          # px entre uno y otro al salir
    TADPOLE_HOP_STAGGER : float = 0.12      # s de diferencia entre el primer salto de cada uno
    TADPOLE_HEALTH : int = 1
    TADPOLE_SIZE : tuple[int, int] = (28, 22)
    TADPOLE_SPEED : float = 155.0
    TADPOLE_HOP_SPEED : float = 420.0
    TADPOLE_HOP_INTERVAL : float = 0.9
    TADPOLE_DAMAGE : int = 1
    TADPOLE_KNOCKBACK : tuple[float, float] = (240.0, 200.0)
    TADPOLE_MAX_ALIVE : int = 6             # con tantos vivos no invoca más
    TADPOLE_WINDUP : float = 0.42
    TADPOLE_FPS : float = 8.0               # cuadros por segundo de la hoja del renacuajo

    # ------------------------------------------------------------------ fase 2: tapar el cielo
    COVER_SKY_JUMP_SPEED : float = 1060.0
    COVER_SKY_HOLD_TIME : float = 1.35      # s que flota arriba tapando el cielo
    COVER_SKY_GRAVITY_SCALE : float = 0.22  # gravedad mientras flota
    COVER_SKY_COOLDOWN : float = 4.5        # s mínimos entre un intento y el siguiente
    ON_BACK_DURATION : float = 2.6          # de espaldas tras caer del cielo (o aturdida): ventana para castigar

    # ------------------------------------------------------------------ la luna rota (la arena)
    MOON_CRACK_WARNING : float = 1.5        # s que una pieza brilla por sus grietas antes de caer
    MOON_MIN_OUTER : int = 2                # piezas firmes (sin contar el trono) con las que deja de agrietar
    MOON_CRACK_FIRST : float = 0.80         # fracción de vida de la rana a la que se agrieta el primer pedazo
    MOON_CRACK_LAST : float = 0.25          # fracción de vida a la que se agrieta el último (el resto, parejo entre
                                            # los dos: con 3 pedazos que pueden caer, a 80 %, 52 % y 25 %)
    MOON_CRACK_RETRY : float = 0.25         # s entre intentos cuando toca agrietar y todas las piezas están ocupadas
    MOON_FALL_GRAVITY : float = 1700.0      # px/s² con que cae una pieza ya suelta
    MOON_FALL_FADE : float = 520.0          # px de caída en los que la pieza se desvanece del todo
    MOON_FALL_GONE : float = 640.0          # px de caída en los que se da por perdida (se quita del mundo)
    MOON_PLATFORM_TILE : int = 4            # px de cada celda de la plataforma one-way de una pieza (fina: sigue el dibujo)
    MOON_PLATFORM_ROWS : int = 8            # filas de celdas: 32 px de grosor, para que no se atraviese al caer rápido
    MOON_EDGE_TRIM : float = 6.0            # px que la plataforma se recorta a cada lado del dibujo (bordes redondeados)
    MOON_STAND_TOLERANCE : float = 8.0      # px de margen para decir que alguien está sobre una pieza
    MOON_GLOW_ALPHA : int = 200             # opacidad máxima del brillo por las grietas (suma de luz)
    MOON_GLOW_PERIOD : float = 0.36         # s de cada latido del brillo, al principio del aviso
    MOON_GLOW_PERIOD_END : float = 0.12     # s de cada latido al final (late cada vez más rápido)
    MOON_SHIVER : float = 2.0               # px que tiembla la pieza agrietada al final del aviso
    MOON_REACH_RUN : float = 0.8            # fracción de la carrera en el aire que se cuenta para decir "se llega"
    MOON_REACH_DASH : float = 0.7           # fracción del dash que se cuenta (un solo dash por salto)
    MOON_REACH_RISE : float = 0.9           # fracción de la altura del salto que se cuenta para subir
    VOID_KILL_DEPTH : float = 340.0         # px bajo el nivel del agua desde los que caer es la derrota
    VOID_CAMERA_DEPTH : float = 520.0       # px bajo el agua que la cámara puede mostrar (el vacío violeta)
    DISSOLVE_TIME : float = 2.4             # se deshace en niebla: fin de la pelea
    DISSOLVE_PUFF_EVERY : float = 0.2       # s entre bocanadas de niebla al deshacerse

    # ------------------------------------------------------------------ el fondo de la luna rota y el destello final
    BACKDROP_FADE_TIME : float = 0.9        # s que tarda el fondo de la luna en tomar la arena (bajo el destello)
    BACKDROP_MARGIN : tuple[int, int] = (24, 22)    # px que el dibujo sobra a cada lado (x, y), para que su vaivén no deje bordes
    BACKDROP_PARALLAX : float = 0.04        # cuánto lo mueve la cámara (muy lejos: casi no se mueve)
    BACKDROP_DRIFT : tuple[float, float] = (14.0, 8.0)      # px de vaivén lento en x e y
    BACKDROP_DRIFT_PERIOD : tuple[float, float] = (23.0, 31.0)  # s de cada vaivén
    MOON_CENTER : tuple[int, int] = (640, 306)  # centro de la luna dentro del PNG del fondo (1280x720)
    MOON_RADIUS : int = 165                 # radio de la luna dentro del PNG
    MOON_GLOW_SIZE : int = 520              # diámetro del brillo suave de la luna (textura de luz, suma luz)
    MOON_GLOW_BASE : int = 105              # opacidad del brillo en reposo (0-255)
    MOON_GLOW_BREATH : int = 45             # cuánto sube y baja con el latido lento
    MOON_GLOW_BREATH_PERIOD : float = 5.5   # s de cada latido
    MOON_GLOW_TINT : Color = (214, 200, 255)    # el tono del brillo en reposo: violeta pálido
    SHATTER_FLASH_ALPHA : int = 230         # opacidad del destello cuando se rompe el reflejo (0-255)
    SHATTER_FLASH_TIME : float = 0.55       # s que tarda en apagarse el destello
    FLARE_TIME : float = 2.8                # s del resplandor final: de la luna que brilla a la pantalla cubierta de luz
    FLARE_IGNITE : float = 0.18             # fracción del resplandor en que el brillo de la luna sube de golpe
    FLARE_SIZE : tuple[int, int] = (360, 1500)  # diámetro del halo al empezar y al terminar el resplandor (px)
    FLARE_ALPHA : int = 255                 # opacidad máxima del halo
    FLARE_VEIL_AT : float = 0.55            # fracción del resplandor en que empieza a subir el velo de luz que lo cubre todo
    FLARE_LIT_ALPHA : int = 200             # opacidad con que el propio fondo se ilumina (el dibujo sumado a sí mismo)
    FLARE_TINT : Color = (255, 244, 214)    # el tono del halo al crecer: luz cálida (ver ``Config.ENDING_FADE_COLOR``)
    ALPHA_STEP : int = 51                   # la opacidad de las imágenes sumadas se cuantiza (el backend guarda una versión por valor)
    GLOW_SIZE_STEPS : int = 16              # tamaños distintos del halo (se preparan una vez, escalados suave)

    SPLASH_SIZE : float = 150.0
    SPLASH_TIME : float = 0.4
    SLAM_WAVE_SIZE : float = 320.0
    SLAM_WAVE_TIME : float = 0.5
    TADPOLE_SPLASH_SIZE : float = 56.0
    TADPOLE_SPLASH_TIME : float = 0.3

    # ------------------------------------------------------------------ colores (paleta del piso 3)
    FOG : Color = (178, 168, 212, 200)      # niebla violácea (al caer, al deshacerse)
    GLINT_PARRY : Color = (242, 206, 116, 235)  # anillo dorado de la lengua: se puede rebatir
    GLINT_DANGER : Color = (220, 60, 60, 225)   # anillo rojo del salto: hay que salir de debajo
    CROAK_RING : Color = (122, 108, 156, 220)   # el anillo del croar (L4 del piso)
    PIN_TINT : Color = (255, 236, 180)          # la lengua clavada se aclara (dorado pálido)
