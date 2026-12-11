from distortium.render.renderer import Color


class ChestTuning:
    '''Números de balance del jefe 2 (买椟还珠), todos juntos para ajustarlos sin buscar en el código.

    Tiempos en segundos, distancias en píxeles del mundo, velocidades en px/s. El cofre solo recibe daño
    en la perla, y solo mientras la tapa está abierta (``OPEN_TIME`` después de cada ataque, o aturdido
    tras rebatirle la mordida); el acorde perfecto (``Attack.resonant``) le llega aunque esté cerrado.
    '''

    # ------------------------------------------------------------------ vida y fases
    MAX_HEALTH : int = 26
    PHASE_TWO_AT : float = 0.50             # fracción de vida en la que se corona y aparece el espejo
    LAST_BREATH_AT : float = 0.15           # fracción en la que pierde los ornamentos y queda abierto hasta caer

    # ------------------------------------------------------------------ cuerpo
    HEIGHT : float = 140.0                  # alto en pantalla del esqueleto (de pie, cerrado)
    BODY_SIZE : tuple[int, int] = (96, 118)  # hitbox de física y de daño (cerrado)
    PEARL_HIT_RADIUS : float = 42.0         # radio de la hurtbox de la perla con la tapa abierta

    # ------------------------------------------------------------------ ritmo
    IDLE_TIME : tuple[float, float] = (0.32, 0.6)       # pausa cerrado entre ataques, al azar en el rango
    IDLE_TIME_F2 : tuple[float, float] = (0.21, 0.42)   # la misma pausa en la fase 2: más apurado
    OPEN_TIME : float = 2.0                 # cuánto queda abierto (la perla expuesta) después de cada ataque
    OPEN_TIME_F2 : float = 1.4
    PARRY_STUN : float = 1.50               # aturdido (y abierto) tras rebatirle la mordida

    # ------------------------------------------------------------------ mordida de tapa (dorada: se rebate)
    BITE_WINDUP : float = 0.55              # anticipación con el destello dorado
    BITE_ACTIVE : float = 0.14              # s en que la tapa muerde y daña
    BITE_RECOVER : float = 0.35
    BITE_LUNGE_SPEED : float = 340.0        # se lanza hacia adelante mientras muerde
    BITE_REACH : tuple[int, int] = (110, 96)    # área delante del cofre (ancho, alto); 36 px se meten en el cuerpo
    BITE_OVERLAP : int = 36
    BITE_DAMAGE : int = 1
    BITE_KNOCKBACK : tuple[float, float] = (440.0, 280.0)
    BITE_PARRY_RECOIL : float = 140.0       # px/s hacia atrás al ser rebatido

    # ------------------------------------------------------------------ lluvia de gemas (roja: se esquiva)
    GEM_RAIN_WINDUP : float = 0.45          # del destello rojo a que caen las gemas
    GEM_RAIN_TIME : float = 0.85            # duración total del ataque
    GEM_RAIN_COUNT : int = 4                # gemas por lluvia (la primera, sobre el jugador)
    GEM_RAIN_COUNT_F2 : int = 5
    GEM_RAIN_MARGIN : float = 72.0          # distancia mínima de las gemas a los bordes de la arena
    GEM_RAIN_JITTER : float = 36.0          # desvío al azar de cada columna
    GEM_STAGGER : float = 0.08              # s entre la caída de una gema y la siguiente
    GEM_SIZE : tuple[int, int] = (30, 30)
    GEM_SPAWN_HEIGHT : float = 360.0        # desde qué altura sobre el suelo caen
    GEM_FALL_SPEED : float = 440.0
    GEM_DAMAGE : int = 1
    GEM_KNOCKBACK : tuple[float, float] = (260.0, 220.0)

    # ------------------------------------------------------------------ monedas (doradas: se rebaten)
    COIN_COUNT : int = 2
    COIN_COUNT_F2 : int = 3
    COIN_TOSS_DELAY : float = 0.22          # del destello a que salen las monedas
    COIN_TOSS_TIME : float = 0.70           # duración total del ataque
    COIN_GLINT_TIME : float = 0.30
    COIN_SIZE : tuple[int, int] = (22, 22)  # hitbox (y tamaño del PNG)
    COIN_SPEED_X : float = 280.0            # velocidad horizontal de la primera; cada una suma COIN_SPEED_STEP
    COIN_SPEED_STEP : float = 95.0
    COIN_SPEED_Y : float = 420.0            # hacia arriba; las impares suman COIN_SPEED_Y_STEP
    COIN_SPEED_Y_STEP : float = 110.0
    COIN_GRAVITY_SCALE : float = 0.55
    COIN_MAX_FALL : float = 900.0
    COIN_BOUNCE_Y : float = 420.0           # rebote mínimo contra el suelo
    COIN_RESTITUTION : float = 0.92         # cuánta velocidad conserva en cada rebote
    COIN_WALL_SPEED : float = 120.0         # velocidad horizontal mínima al rebotar contra un borde
    COIN_LIFETIME : float = 4.20
    COIN_MAX_BOUNCES : int = 6
    COIN_SPIN : float = 360.0               # grados por segundo que gira al volar
    COIN_SPIN_STEP : float = 6.0            # el ángulo se redondea a múltiplos de esto (caché del backend pygame)
    COIN_DAMAGE : int = 1
    COIN_KNOCKBACK : tuple[float, float] = (240.0, 200.0)
    COIN_DEFLECT_SPEED : float = 420.0      # velocidad con la que sale rebatida (parry)

    # ------------------------------------------------------------------ fase 2, último aliento y final
    PHASE2_TIME : float = 0.80              # la transformación (se corona)
    MIRROR_SWAP_TIME : float = 4.50         # cada cuánto el cofre y su espejo cambian de lado
    MIRROR_MARGIN : float = 12.0            # distancia mínima del espejo al borde
    MIRROR_OPACITY : float = 0.88
    MIRROR_VANISH_TIME : float = 0.45
    DISSOLVE_TIME : float = 2.00            # se deshace en polvo dorado
    DISSOLVE_PUFF_EVERY : float = 0.16

    # ------------------------------------------------------------------ feedback (ver ``ChestFeedback``)
    BITE_SPARK_SIZE : float = 120.0         # el destello donde cierra la mordida
    BITE_SPARK_TIME : float = 0.2
    COIN_SPARK_SIZE : float = 56.0          # la chispa dorada de una moneda al lanzarse o rebotar
    COIN_SPARK_TIME : float = 0.18
    GEM_CRACK_SIZE : float = 130.0          # la grieta roja que deja cada gema en el suelo
    GEM_CRACK_TIME : float = 0.9

    # ------------------------------------------------------------------ colores
    TELEGRAPH_GOLD : Color = (242, 206, 116, 245)   # aviso dorado: se puede rebatir
    TELEGRAPH_RED : Color = (214, 48, 44, 245)      # aviso rojo: hay que esquivar
    PEARL_ACCENT : Color = (0xCF, 0xC8, 0xB8, 230)  # la perla opaca: el espejo, el último aliento
    DUST : Color = (242, 206, 116, 210)             # el polvo dorado en que se deshace
    GLINT_SIZE : tuple[int, int] = (54, 42)         # el destello de aviso, sobre la boca
