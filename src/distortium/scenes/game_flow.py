from __future__ import annotations

from collections.abc import Callable

from pygame import Vector2

from distortium.audio.music_player import MusicPlayer
from distortium.audio.sound_library import SoundLibrary
from distortium.challenges.challenge import Challenge
from distortium.challenges.records import ChallengeRecords, RecordUpdate
from distortium.challenges.run_stats import RunStats
from distortium.input.input_state import InputState
from distortium.render.text import TextCache
from distortium.scenes.challenge_result_scene import ChallengeResultScene
from distortium.scenes.challenge_select_scene import ChallengeSelectScene
from distortium.scenes.death_policy import DeathPolicy
from distortium.scenes.fade_transition import FadeTransition
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.game_session import GameSession
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.main_menu_scene import MainMenuScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.scene import Scene
from distortium.scenes.scene_manager import SceneManager
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class GameFlow:
    '''El recorrido de la partida: qué escena viene después de cada cosa (patrón Mediator).

    Reúne lo que comparten las escenas (recursos, entrada, texto, tamaño de la vista, registros) y lo
    que sobrevive entre ellas (``GameSession``). Las escenas no se conocen entre sí: avisan aquí y el
    flujo pide el cambio al ``SceneManager`` con su transición.

    Recorrido::

        menú principal -> Historia -> intro (viñetas) -> pisos (StoryMode) -> final (estrellas, viñetas) -> menú
                                                          muere -> game over -> reintentar | menú
                       -> Desafío  -> selección -> juego (ChallengeMode) -> resultados
                       -> Salir    -> ``on_quit`` (lo pone ``Game``)

    Cómo empieza la partida lo decide el modo (``GameMode.begin``): la historia pasa por la intro, el
    desafío entra directo a la arena. En el juego, completar un nivel y morir también los decide el modo:
    la historia pasa de piso o abre el final (``Progression``) y al morir sigue su ``DeathPolicy`` (el
    game over); el desafío muestra los resultados. Esc abre la pausa (``PauseScene``, apilada encima del
    juego congelado), que puede abandonar (el modo decide adónde se vuelve). La pausa, las viñetas y el
    game over bajan la música mientras están a la vista (cada escena en su ``enter``/``exit``).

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
        '''Historia, siempre desde el principio (todavía no se guarda el progreso): la empieza el modo.'''
        mode = self._story()
        self.session.mode = mode
        mode.begin(self)

    def challenge_select(self) -> None:
        self.scenes.change(lambda: self._menu(ChallengeSelectScene(self)), FadeTransition())

    def start_challenge(self, challenge : Challenge) -> None:
        mode = ChallengeMode(challenge, self.records)
        self.session.mode = mode
        mode.begin(self)

    def show_result(self, challenge : Challenge, stats : RunStats, update : RecordUpdate) -> None:
        '''Termina un desafío: la pantalla de resultados (con el fundido pálido de la niebla si murió).'''
        color = Config.FADE_COLOR if stats.victory else Config.DEATH_FADE_COLOR
        self.scenes.change(lambda: self._menu(ChallengeResultScene(self, challenge, stats, update)), FadeTransition(color))

    def quit(self) -> None:
        self.on_quit()

    # ------------------------------------------------------------------ pausa

    def pause(self) -> None:
        '''Esc en el juego. Si hay un tutorial en curso se hace cargo de la tecla (la pausa se abre al soltarla,
        salvo que se mantenga y salte el tutorial); si no, abre la pausa.'''
        tutorial = self.session.tutorial
        if tutorial is None or not tutorial.intercept_back():
            self.pause_now()

    def pause_now(self) -> None:
        if not self.scenes.transitioning:
            self.scenes.push(PauseScene(self))

    def resume(self) -> None:
        if isinstance(self.scenes.current, PauseScene):
            self.scenes.pop()

    def abandon(self) -> None:
        '''Abandonar desde la pausa: el modo decide adónde (la historia al menú, el desafío a la selección).'''
        SoundLibrary.shared().stop_loops()
        mode = self.session.mode
        if mode is None:
            self.main_menu()
        else:
            mode.on_abandon(self)

    # ------------------------------------------------------------------ juego

    def retry_level(self) -> None:
        '''Reconstruye el nivel actual entero, con el jugador en el checkpoint de la sesión.'''
        self.scenes.change(self._gameplay, FadeTransition(Config.DEATH_FADE_COLOR))

    def game_over(self) -> None:
        '''La pantalla de derrota de la historia, con el fundido pálido de la niebla. La sesión conserva el
        modo, el nivel y el checkpoint: reintentar vuelve ahí.'''
        self.scenes.change(lambda: GameOverScene(self), FadeTransition(Config.DEATH_FADE_COLOR))

    def retry_from_game_over(self) -> None:
        '''Reintentar desde el game over: el nivel desde el checkpoint, con un fundido pálido corto.'''
        self.scenes.change(self._gameplay, FadeTransition(
            Config.DEATH_FADE_COLOR, Config.DEATH_RETRY_FADE_OUT, Config.DEATH_RETRY_FADE_HOLD, Config.DEATH_RETRY_FADE_IN))

    def play_intro(self, on_complete : Callable[[], None]) -> None:
        '''Las viñetas de la intro; al terminarlas (o saltarlas) se llama ``on_complete``.'''
        self.scenes.change(lambda: VignetteScene.intro(self, on_complete), FadeTransition())

    def play_interlude(self, level : str, on_complete : Callable[[], None], from_light : bool = False) -> None:
        '''Las viñetas entre pisos de ``level`` y después ``on_complete``. Con ``from_light`` se entra desde la luz
        del resplandor de la luna (el último piso), sin pasar por negro.'''
        if level not in VignetteScene.INTERLUDES:
            on_complete()
            return
        self.scenes.change(lambda: VignetteScene.interlude(self, level, on_complete),
                           self._light_transition() if from_light else FadeTransition())

    def play_ending(self) -> None:
        '''El final de la historia: las viñetas de la mañana, y de vuelta al menú.

        Se llega desde el resplandor de la luna rota (``BrokenMoonBackdrop.flare``), que ya cubrió la pantalla
        con ``Config.ENDING_FADE_COLOR``: el fundido arranca cubierto (sin tiempo de salida, el cambio de escena
        es en el acto) y es la luz la que se retira (``ENDING_FADE_IN_TIME``) y deja ver la primera viñeta.'''
        self.scenes.change(lambda: VignetteScene.ending(self, self.main_menu), self._light_transition())

    def play_morning(self) -> None:
        '''Las viñetas de la mañana después del interludio del último piso: un fundido normal.'''
        self.scenes.change(lambda: VignetteScene.ending(self, self.main_menu), FadeTransition())

    @staticmethod
    def _light_transition() -> FadeTransition:
        '''El fundido que arranca cubierto por la luz del resplandor y se retira.'''
        return FadeTransition(Config.ENDING_FADE_COLOR, out_time=Config.ENDING_FADE_OUT_TIME,
                              hold_time=Config.ENDING_FADE_HOLD_TIME, in_time=Config.ENDING_FADE_IN_TIME)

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
        '''Una historia nueva: el tutorial vuelve a estar disponible.'''
        self.session.tutorial_done = False
        return StoryMode(self.progression, self.death_policy)

    def _enter(self, level : str) -> Scene:
        '''Se llama con la pantalla ya cubierta: recién ahora cambia el nivel de la sesión.'''
        self.session.start_level(level)
        return self._gameplay()

    def _gameplay(self) -> Scene:
        SoundLibrary.shared().stop_loops()
        scene = GameplayScene(self)
        self.session.tutorial = None
        if self.session.mode is not None:
            self.session.mode.prepare(scene.level, self)
        return scene

    def _menu(self, scene : Scene) -> Scene:
        '''Al volver a un menú la partida terminó: la sesión queda sin modo.'''
        self.session.mode = None
        SoundLibrary.shared().stop_loops()
        return scene
