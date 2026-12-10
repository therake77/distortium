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
    PARRY = "parry"
    ATTACK = "attack"          # estocada horizontal del diapasón
    ATTACK_UP = "attack_up"    # estocada hacia arriba
    ATTACK_DOWN = "attack_down"    # estocada hacia abajo en el aire (rebota al acertar)
    COMBO_1 = "combo_1"
    COMBO_2 = "combo_2"
    COMBO_3 = "combo_3"
    COMBO_4 = "combo_4"
    CARGA_ONDA = "carga_onda"
    DODGE = "dodge"
    HURT = "hurt"              # empujado (golpe recibido, onda): el control no responde
