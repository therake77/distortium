from distortium.render.renderer import Color


class FrogTuning:
    '''Números de balance del jefe 3 (井底之蛙, la rana en el fondo del pozo), todos juntos para ajustarlos
    sin buscar en el código.

    Tiempos en segundos, distancias en píxeles del mundo, velocidades en px/s. La pelea: lengua (dorada:
    se rebate y queda clavada como plataforma), salto aplastante (rojo: hay que salir de la sombra),
    croar (tira del jugador hacia el centro) y renacuajos. Cada golpe que recibe ensancha el pozo; en la
    segunda mitad salta a tapar el cielo y, si se la golpea en el aire, cae de espaldas. Al morir se abre
    el cielo (temp/jefes.md, jefe 3).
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
    SLAM_MAX_SPEED_X : float = 900.0        # tope horizontal del salto (también al tapar el cielo)
    SLAM_SHAKE : float = 0.45               # temblor al caer

    # ------------------------------------------------------------------ croar (tira hacia el centro)
    CROAK_WINDUP : float = 0.42
    CROAK_DURATION : float = 1.25           # s que tira del jugador
    CROAK_RECOVER : float = 0.45
    CROAK_PULL_SPEED : float = 320.0        # px/s del tirón hacia el centro de la arena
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

    # ------------------------------------------------------------------ el pozo
    WELL_INITIAL_OPENING : float = 0.18     # 0 cerrado, 1 cielo entero
    WELL_OPENING_PER_HIT : float = 0.06     # cada golpe que recibe la rana ensancha el pozo
    WELL_MAX_OPENING_ALIVE : float = 0.85   # mientras viva, el pozo no se abre del todo
    WELL_OPEN_SPEED : float = 0.85          # apertura por segundo hacia la apertura pedida
    WELL_SKY_SPEEDUP : float = 1.4          # al abrirse el cielo, la apertura corre más rápido
    WELL_CEILING_LIFT : float = 220.0       # px que sube el primer plano al abrirse el cielo
    WELL_WIDEN_LIFT : float = 0.45          # fracción de ese recorrido que sube mientras se ensancha
    WELL_WIDEN_TIME : float = 0.45          # s de cada subida al ensancharse
    WELL_SKY_OPEN_TIME : float = 1.6        # s que tarda el techo en abrirse al vencerla
    DISSOLVE_TIME : float = 2.4             # se deshace en niebla: fin de la pelea
    DISSOLVE_PUFF_EVERY : float = 0.2       # s entre bocanadas de niebla al deshacerse

    # ------------------------------------------------------------------ feedback (ver ``FrogFeedback``)
    SPLASH_SIZE : float = 150.0             # la salpicadura de la lengua y del aplastamiento
    SPLASH_TIME : float = 0.4
    SLAM_WAVE_SIZE : float = 320.0          # la onda que corre por el suelo al aplastar
    SLAM_WAVE_TIME : float = 0.5
    TADPOLE_SPLASH_SIZE : float = 56.0      # la salpicadura pequeña de los renacuajos al nacer o deshacerse
    TADPOLE_SPLASH_TIME : float = 0.3

    # ------------------------------------------------------------------ colores (paleta del piso 3)
    FOG : Color = (178, 168, 212, 200)      # niebla violácea (al caer, al deshacerse)
    GLINT_PARRY : Color = (242, 206, 116, 235)  # anillo dorado de la lengua: se puede rebatir
    GLINT_DANGER : Color = (220, 60, 60, 225)   # anillo rojo del salto: hay que salir de debajo
    CROAK_RING : Color = (122, 108, 156, 220)   # el anillo del croar (L4 del piso)
    PIN_TINT : Color = (255, 236, 180)          # la lengua clavada se aclara (dorado pálido)
