from enum import StrEnum


class MovementEvent(StrEnum):
    '''Lo que ``PlayerController`` avisa a quien se suscriba (sonido, efectos, estadísticas).

    El controlador solo avisa: no sabe qué suena ni qué se ve cuando el profesor salta o aterriza.
    '''
    JUMPED = "jumped"          # despegó con un salto propio (del suelo o de una pared)
    LANDED = "landed"          # volvió a tocar el suelo después de estar en el aire
    DASHED = "dashed"          # arrancó un dash
    STEPPED = "stepped"
    THROWN = "thrown"
    CAUGHT = "caught"
