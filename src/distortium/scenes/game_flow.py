from __future__ import annotations

from collections.abc import Callable

from pygame import Vector2

from distortium.audio.music_player import MusicPlayer
from distortium.challenges.challenge import Challenge
from distortium.challenges.records import ChallengeRecords, RecordUpdate
from distortium.challenges.run_stats import RunStats
from distortium.input.input_state import InputState
from distortium.render.text import TextCache
from distortium.scenes.challenge_result_scene import ChallengeResultScene
from distortium.scenes.challenge_select_scene import ChallengeSelectScene
from distortium.scenes.death_policy import DeathPolicy
from distortium.scenes.fade_transition import FadeTransition
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.game_session import GameSession
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.main_menu_scene import MainMenuScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.scene import Scene
from distortium.scenes.scene_manager import SceneManager
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class GameFlow:
    '''El recorrido de la partida: qué escena viene después de cada cosa (patrón Mediator).

    Reúne lo que comparten las escenas (recursos, entrada, texto, tamaño de la vista, registros) y lo
    que sobrevive entre ellas (``GameSession``). Las escenas no se conocen entre sí: avisan aquí y el
    flujo pide el cambio al ``SceneManager`` con su transición.

    Recorrido::

        menú principal -> Historia -> juego (StoryMode)
                       -> Desafío  -> selección -> juego (ChallengeMode) -> resultados
                       -> Salir    -> ``on_quit`` (lo pone ``Game``)

    En el juego, completar un nivel y morir los decide el modo de la sesión (``GameMode``): la historia
    pasa de piso o reintenta (``Progression``, ``DeathPolicy``); el desafío muestra los resultados. Esc
    abre la pausa (``PauseScene``, apilada encima del juego congelado), que puede abandonar (el modo
    decide adónde se vuelve).

    ``music``: la música de fondo (``MusicPlayer``), una sola para todo el juego: empieza en el menú y
    sigue entre escenas. Siempre existe (sin audio, en silencio), así que las escenas la usan sin
    preguntar: ``flow.music.duck()`` la baja (pausa, viñetas) y ``flow.music.restore()`` la devuelve.
    '''

    scenes : SceneManager
    assets : AssetManager
    input : InputState
    viewport : Vector2
    session : GameSession
    progression : Progression
    death_policy : DeathPolicy
    records : ChallengeRecords
    text : TextCache
    on_quit : Callable[[], None]
    music : MusicPlayer

    def __init__(
            self,
            scenes : SceneManager,
            assets : AssetManager,
            input_state : InputState,
            viewport : Vector2,
            session : GameSession,
            progression : Progression,
            death_policy : DeathPolicy,
            records : ChallengeRecords,
            text : TextCache,
            on_quit : Callable[[], None],
            music : MusicPlayer | None = None
        ) -> None:
        self.scenes = scenes
        self.assets = assets
        self.input = input_state
        self.viewport = Vector2(viewport)
        self.session = session
        self.progression = progression
        self.death_policy = death_policy
        self.records = records
        self.text = text
        self.on_quit = on_quit
        self.music = music if music is not None else MusicPlayer.silent()

    def start(self, scene : str) -> None:
        '''Arranca el juego (sin transición: se llama antes del bucle). ``scene`` es "menu" o el nombre
        de un nivel, que se juega directo en modo historia (para desarrollar; ver ``Config.START_SCENE``).'''
        if scene == "menu":
            self.scenes.change(lambda: MainMenuScene(self))
            return
        self.session.mode = self._story()
        self.session.start_level(scene)
        self.scenes.change(self._gameplay)

    # ------------------------------------------------------------------ menús

    def main_menu(self) -> None:
        self.scenes.change(lambda: self._menu(MainMenuScene(self)), FadeTransition())

    def start_story(self) -> None:
        '''Historia, siempre desde el primer piso (todavía no se guarda el progreso).'''
        mode = self._story()
        self.session.mode = mode
        self.scenes.change(lambda: self._enter(mode.first_level), FadeTransition())

    def challenge_select(self) -> None:
        self.scenes.change(lambda: self._menu(ChallengeSelectScene(self)), FadeTransition())

    def start_challenge(self, challenge : Challenge) -> None:
        self.session.mode = ChallengeMode(challenge, self.records)
        self.scenes.change(lambda: self._enter(challenge.level), FadeTransition())

    def show_result(self, challenge : Challenge, stats : RunStats, update : RecordUpdate) -> None:
        '''Termina un desafío: la pantalla de resultados (con el fundido pálido de la niebla si murió).'''
        color = Config.FADE_COLOR if stats.victory else Config.DEATH_FADE_COLOR
        self.scenes.change(lambda: self._menu(ChallengeResultScene(self, challenge, stats, update)), FadeTransition(color))

    def quit(self) -> None:
        self.on_quit()

    # ------------------------------------------------------------------ pausa

    def pause(self) -> None:
        if not self.scenes.transitioning:
            self.scenes.push(PauseScene(self))

    def resume(self) -> None:
        if isinstance(self.scenes.current, PauseScene):
            self.scenes.pop()

    def abandon(self) -> None:
        '''Abandonar desde la pausa: el modo decide adónde (la historia al menú, el desafío a la selección).'''
        mode = self.session.mode
        if mode is None:
            self.main_menu()
        else:
            mode.on_abandon(self)

    # ------------------------------------------------------------------ juego

    def retry_level(self) -> None:
        '''Reconstruye el nivel actual entero, con el jugador en el checkpoint de la sesión.'''
        self.scenes.change(self._gameplay, FadeTransition(Config.DEATH_FADE_COLOR))

    def advance_to(self, level : str) -> None:
        '''Pasa a ``level`` (desde su inicio) con un fundido a negro.'''
        self.scenes.change(lambda: self._enter(level), FadeTransition())

    def complete_level(self) -> None:
        if self.session.mode is not None:
            self.session.mode.on_level_completed(self)

    def player_died(self) -> None:
        if self.session.mode is not None:
            self.session.mode.on_player_died(self)

    def reach_checkpoint(self, position : Vector2) -> None:
        self.session.reach_checkpoint(position)

    # ------------------------------------------------------------------ fábricas de escenas

    def _story(self) -> StoryMode:
        return StoryMode(self.progression, self.death_policy)

    def _enter(self, level : str) -> Scene:
        '''Se llama con la pantalla ya cubierta: recién ahora cambia el nivel de la sesión.'''
        self.session.start_level(level)
        return self._gameplay()

    def _gameplay(self) -> Scene:
        scene = GameplayScene(self)
        if self.session.mode is not None:
            self.session.mode.prepare(scene.level)
        return scene

    def _menu(self, scene : Scene) -> Scene:
        '''Al volver a un menú la partida terminó: la sesión queda sin modo.'''
        self.session.mode = None
        return scene
