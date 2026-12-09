from pygame import Vector2

from distortium.input.input_state import InputState
from distortium.scenes.death_policy import DeathPolicy
from distortium.scenes.fade_transition import FadeTransition
from distortium.scenes.game_session import GameSession
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.progression import Progression
from distortium.scenes.scene import Scene
from distortium.scenes.scene_manager import SceneManager
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class GameFlow:
    '''El recorrido de la partida: qué escena viene después de cada cosa (patrón Mediator).

    Reúne lo que comparten las escenas (recursos, entrada, tamaño de la vista) y lo que sobrevive
    entre ellas (``GameSession``). Las escenas no se conocen entre sí: avisan aquí (``player_died``,
    ``complete_level``) y el flujo pide el cambio al ``SceneManager`` con su transición:

    - morir: lo decide la ``DeathPolicy`` (hoy ``RetryLevel`` -> ``retry_level``);
    - completar un nivel: ``Progression`` dice cuál sigue, con un fundido a negro.

    Futuras escenas (``MainMenuScene``, ``PauseScene``, ``GameOverScene``) se construirían desde aquí.
    '''

    scenes : SceneManager
    assets : AssetManager
    input : InputState
    viewport : Vector2
    session : GameSession
    progression : Progression
    death_policy : DeathPolicy

    def __init__(
            self,
            scenes : SceneManager,
            assets : AssetManager,
            input_state : InputState,
            viewport : Vector2,
            session : GameSession,
            progression : Progression,
            death_policy : DeathPolicy
        ) -> None:
        self.scenes = scenes
        self.assets = assets
        self.input = input_state
        self.viewport = Vector2(viewport)
        self.session = session
        self.progression = progression
        self.death_policy = death_policy

    def start(self, level : str) -> None:
        '''Arranca la partida en ``level`` (sin transición: se llama antes del bucle).'''
        self.session.start_level(level)
        self.scenes.change(self._gameplay)

    def retry_level(self) -> None:
        '''Reconstruye el nivel actual entero, con el jugador en el checkpoint de la sesión.'''
        self.scenes.change(self._gameplay, FadeTransition(Config.DEATH_FADE_COLOR))

    def complete_level(self) -> None:
        '''Pasa al nivel siguiente de ``Progression`` con un fundido a negro.'''
        following = self.progression.next_after(self.session.level)
        self.scenes.change(lambda: self._enter(following), FadeTransition())

    def player_died(self) -> None:
        self.death_policy.on_player_died(self)

    def reach_checkpoint(self, position : Vector2) -> None:
        self.session.reach_checkpoint(position)

    # ------------------------------------------------------------------ fábricas de escenas

    def _enter(self, level : str) -> Scene:
        '''Se llama con la pantalla ya cubierta: recién ahora cambia el nivel de la sesión.'''
        self.session.start_level(level)
        return self._gameplay()

    def _gameplay(self) -> Scene:
        return GameplayScene(self)
