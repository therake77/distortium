from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, override

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class DeathPolicy(ABC):
    '''Qué pasa cuando el jugador muere (patrón Strategy).

    La escena de juego no decide: le pasa la muerte a ``GameFlow`` y este a la política activa.
    La historia usa ``GameOverPolicy``; ``RetryLevel`` queda como alternativa sin pantalla intermedia.
    Punto de extensión para ``LivesPolicy`` (todavía no existe): restaría una vida de ``GameSession`` y,
    con vidas, reintentaría como ``RetryLevel``; sin vidas, abriría el game over como ``GameOverPolicy``.
    '''

    @abstractmethod
    def on_player_died(self, flow : GameFlow) -> None:
        pass


class RetryLevel(DeathPolicy):
    '''Reintento sin límite: el nivel se reconstruye entero con el jugador en el checkpoint de la sesión.'''

    @override
    def on_player_died(self, flow : GameFlow) -> None:
        flow.retry_level()


class GameOverPolicy(DeathPolicy):
    '''Al morir se abre la pantalla de derrota (``GameOverScene``): reintentar desde el checkpoint o volver
    al menú principal.'''

    @override
    def on_player_died(self, flow : GameFlow) -> None:
        flow.game_over()
