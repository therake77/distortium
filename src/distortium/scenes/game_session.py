from __future__ import annotations

from typing import TYPE_CHECKING

from pygame import Vector2

if TYPE_CHECKING:
    from distortium.levels.tutorial.tutorial_system import TutorialSystem
    from distortium.scenes.game_mode import GameMode


class GameSession:
    '''Datos de la partida que sobreviven a los cambios de escena.

    ``level``: el nivel (piso) que se está jugando, por su nombre en ``LevelRegistry``.
    ``checkpoint``: dónde reaparece el jugador si muere en ese nivel (``None``: en el inicio del nivel).
    Vale solo para ``level``: al pasar a otro nivel se borra.
    ``mode``: cómo se juega (``StoryMode`` o ``ChallengeMode``); ``None`` en los menús, antes de elegir.
    ``tutorial_done``: el tutorial del piso 1 ya se completó o se saltó en esta partida: no vuelve a aparecer
    al reintentar ni al volver a ese nivel. ``tutorial``: el tutorial en curso, si lo hay (``GameFlow.pause`` le
    cede la tecla de pausa).

    Los niveles la reciben al construirse (``LevelRegistry.create``) para saber dónde poner al jugador.
    Más adelante guardará también las vidas (``LivesPolicy``).
    '''

    level : str
    checkpoint : Vector2 | None
    mode : GameMode | None
    tutorial_done : bool
    tutorial : TutorialSystem | None

    def __init__(self, level : str, mode : GameMode | None = None) -> None:
        self.level = level
        self.checkpoint = None
        self.mode = mode
        self.tutorial_done = False
        self.tutorial = None

    def start_level(self, level : str) -> None:
        '''Empieza ``level`` desde su inicio (sin checkpoint).'''
        self.level = level
        self.checkpoint = None

    def reach_checkpoint(self, position : Vector2) -> None:
        self.checkpoint = Vector2(position)
