from collections.abc import Callable
from pathlib import Path

from pygame import Vector2

from distortium.audio.music_player import MusicPlayer
from distortium.input.input_state import InputState
from distortium.scenes.death_policy import DeathPolicy
from distortium.scenes.ending_scene import EndingScene
from distortium.scenes.fade_transition import FadeTransition
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.game_session import GameSession
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.scene import Scene
from distortium.scenes.scene_manager import SceneManager
from distortium.scenes.title_scene import TitleScene
from distortium.scenes.vignette_scene import VignetteScene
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
    quit_requested : bool
    music : MusicPlayer
    _on_quit : Callable[[], None] | None

    def __init__(
            self,
            scenes : SceneManager,
            assets : AssetManager,
            input_state : InputState,
            viewport : Vector2,
            session : GameSession,
            progression : Progression,
            death_policy : DeathPolicy,
            on_quit : Callable[[], None] | None = None,
            music : MusicPlayer | None = None
        ) -> None:
        self.scenes = scenes
        self.assets = assets
        self.input = input_state
        self.viewport = Vector2(viewport)
        self.session = session
        self.progression = progression
        self.death_policy = death_policy
        self.quit_requested = False
        self._on_quit = on_quit
        self.music = music or MusicPlayer(None, Path())

    def start(self, level : str) -> None:
        '''Arranca la partida en ``level`` (sin transición: se llama antes del bucle).'''
        self.quit_requested = False
        self.session.start_level(level)
        self.scenes.change(self._gameplay)

    def start_title(self) -> None:
        '''Arranca en la pantalla de título (sin transición: para inicio directo al menú).'''
        self.quit_requested = False
        self.scenes.change(self._title)

    def start_intro(self) -> None:
        '''Inicia las viñetas de introducción con fundido.'''
        self.scenes.change(self._intro, FadeTransition())

    def start_from_intro(self) -> None:
        '''Entra al primer piso de la progresión al terminar la introducción.'''
        first = self.progression.first
        self.scenes.change(lambda: self._enter(first), FadeTransition())

    def pause(self) -> None:
        '''Apila la pausa sobre la escena activa sin destruirla.'''
        if self.scenes.transitioning or isinstance(self.scenes.current, PauseScene):
            return
        self.input.clear()
        self.music.duck()
        self.scenes.push(PauseScene(self))

    def resume(self) -> None:
        '''Cierra la pausa activa y devuelve el control a la escena inferior.'''
        if isinstance(self.scenes.current, PauseScene):
            self.scenes.pop()
            self.input.clear()
            self.music.restore()

    def restart_level(self) -> None:
        '''Reinicia el nivel actual desde el checkpoint de sesión.'''
        self.music.restore()
        self.scenes.change(self._gameplay, FadeTransition())

    def retry_level(self) -> None:
        '''Reconstruye el nivel actual entero, con el jugador en el checkpoint de la sesión.'''
        self.music.restore()
        self.scenes.change(
            self._gameplay,
            FadeTransition(Config.DEATH_FADE_COLOR, Config.DEATH_RETRY_FADE_OUT, Config.DEATH_RETRY_FADE_HOLD, Config.DEATH_RETRY_FADE_IN),
        )

    def open_game_over(self) -> None:
        '''Muestra la pantalla de derrota en niebla.'''
        self.music.duck()
        self.scenes.change(self._game_over, FadeTransition(Config.DEATH_FADE_COLOR))

    def start_ending(self) -> None:
        '''Abre el cielo de estrellas del final.'''
        self.scenes.change(self._ending, FadeTransition())

    def start_ending_vignettes(self) -> None:
        '''Muestra las viñetas finales tras el cielo de estrellas.'''
        self.scenes.change(self._ending_vignettes, FadeTransition())

    def return_to_title(self) -> None:
        '''Vuelve al menú principal con fundido.'''
        self.music.restore()
        self.scenes.change(self._title, FadeTransition())

    def quit_game(self) -> None:
        '''Solicita cerrar la aplicación de forma limpia.'''
        self.quit_requested = True
        if self._on_quit is not None:
            self._on_quit()

    def complete_level(self) -> None:
        '''Pasa al nivel siguiente de ``Progression`` con un fundido a negro.'''
        if self.progression.is_final(self.session.level):
            self.start_ending()
            return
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

    def _title(self) -> Scene:
        return TitleScene(self)

    def _intro(self) -> Scene:
        return VignetteScene.intro(self)

    def _game_over(self) -> Scene:
        return GameOverScene(self)

    def _ending(self) -> Scene:
        return EndingScene(self)

    def _ending_vignettes(self) -> Scene:
        return VignetteScene.ending(self)
