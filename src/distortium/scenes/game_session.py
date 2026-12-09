from pygame import Vector2


class GameSession:
    '''Datos de la partida que sobreviven a los cambios de escena.

    ``level``: el nivel (piso) que se está jugando, por su nombre en ``LevelRegistry``.
    ``checkpoint``: dónde reaparece el jugador si muere en ese nivel (``None``: en el inicio del nivel).
    Vale solo para ``level``: al pasar a otro nivel se borra.

    Los niveles la reciben al construirse (``LevelRegistry.create``) para saber dónde poner al jugador.
    Más adelante guardará también las vidas (``LivesPolicy``).
    '''

    level : str
    checkpoint : Vector2 | None

    def __init__(self, level : str) -> None:
        self.level = level
        self.checkpoint = None

    def start_level(self, level : str) -> None:
        '''Empieza ``level`` desde su inicio (sin checkpoint).'''
        self.level = level
        self.checkpoint = None

    def reach_checkpoint(self, position : Vector2) -> None:
        self.checkpoint = Vector2(position)
