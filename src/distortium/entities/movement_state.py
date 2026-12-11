from enum import StrEnum


class MovementState(StrEnum):
    '''Estado de movimiento del jugador. Lo escribe el controlador en ``entity.state``
    y lo lee el visual para elegir la animación. Al ser ``StrEnum`` sus valores son
    strings, compatibles con los diccionarios de gráficos por nombre de estado.
    '''
    IDLE = "idle"
    RUN = "run"
    JUMP = "jump"
    FALL = "fall"
    WALL_SLIDE = "wall_slide"
    DASH = "dash"              # desplazamiento corto y rápido (por defecto, paso atrás)
    PARRY = "parry"            # guardia: el diapasón cruzado en diagonal (ventana activa)
    PARRY_RIPOSTE = "parry_riposte"    # rebatió: empuja el asta hacia adelante y vuelve a la guardia
    PARRY_RECOVER = "parry_recover"    # la ventana pasó sin rebatir: la punta cae, expuesto
    ATTACK = "attack"          # estocada horizontal del diapasón (el final del combo)
    SWEEP = "sweep"            # combo 1: barrido de arriba-atrás a adelante-abajo
    COUNTER_SWEEP = "counter_sweep"    # combo 2: contrabarrido de abajo a arriba
    SLAM = "slam"              # combo 3: golpe descendente con el peso del asta
    WAVE_CHARGE = "wave_charge"        # carga la onda: el diapasón vertical en alto, las púas vibran
    WAVE_RELEASE = "wave_release"      # clava el pomo en el suelo: de ahí sale la onda
    ATTACK_UP = "attack_up"    # estocada hacia arriba
    ATTACK_DOWN = "attack_down"    # estocada hacia abajo en el aire (rebota al acertar)
    THROW = "throw"            # lanza el diapasón como boomerang
    HURT = "hurt"              # empujado (golpe recibido, onda): el control no responde
