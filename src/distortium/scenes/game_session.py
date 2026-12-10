from pygame import Vector2

from distortium.shared.config import Config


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
    level_time : float          # s jugados en ``level`` (incluye los reintentos)
    run_time : float            # s jugados desde el primer piso

    def __init__(self, level : str) -> None:
        self.level = level
        self.checkpoint = None
        self.level_time = 0.0
        self.run_time = 0.0

    def start_level(self, level : str) -> None:
        '''Empieza ``level`` desde su inicio (sin checkpoint).'''
        self.level = level
        self.checkpoint = None
        self.level_time = 0.0
        if level == Config.LEVEL_ORDER[0]:
            self.run_time = 0.0

    def tick(self, dt : float) -> None:
        self.level_time += dt
        self.run_time += dt

    def reach_checkpoint(self, position : Vector2) -> None:
        self.checkpoint = Vector2(position)
