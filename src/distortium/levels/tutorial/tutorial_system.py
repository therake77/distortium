from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.attack import Attack
from distortium.entities.movement_event import MovementEvent
from distortium.entities.parry import ParryEvent
from distortium.entities.player import Player
from distortium.entities.wave_charge import WaveFired
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.levels.tutorial.practice_dummy import PracticeDummy
from distortium.levels.tutorial.tutorial_host import TutorialHost
from distortium.levels.tutorial.tutorial_signal import TutorialSignal
from distortium.levels.tutorial.tutorial_step import TutorialStep, TutorialSteps
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.ui.tutorial_prompt import TutorialPrompt
from distortium.world.base import World, WorldSystem

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow
    from distortium.scenes.game_session import GameSession


class TutorialSystem(WorldSystem):
    '''El tutorial contextual del piso 1: recorre una cadena de ``TutorialStep`` y cada paso avanza cuando
    el jugador hace lo que pide.

    Las acciones llegan como señales (``TutorialSignal``, patrón Observer): el sistema escucha al
    controlador del jugador (salto, lanzamiento, dash, parry, onda) y al atril de práctica
    (``PracticeDummy``), y mira la distancia recorrida y el acorde en cada paso. Solo cuenta la señal del
    paso activo. Al completar uno suena ``SoundCue.TUTORIAL_OK`` y pasa ``Config.TUTORIAL_STEP_PAUSE`` s antes del
    siguiente (lo que ocurra en esa espera no cuenta). El cartel (``TutorialPrompt``) muestra el paso
    activo; el atril lanza sus pulsos solo en los pasos que lo piden (``TutorialStep.provoke``).

    Termina al completar el último paso, al saltarlo o al pasar de ``Config.TUTORIAL_LENGTH`` px. Al terminar
    marca ``GameSession.tutorial_done`` (no se repite al reintentar), esconde el cartel y retira el atril y
    el sistema del mundo.

    Esc: se resuelve con ``intercept_back``, que ``GameFlow.pause`` consulta antes de pausar. Mientras
    el tutorial está activo, la pausa no se abre al apretar sino al soltar: si se mantiene
    ``Config.TUTORIAL_SKIP_HOLD`` s se salta el tutorial, y si se suelta antes se abre la pausa (``pause``).
    Solo cuenta la pulsación que pasó por ``intercept_back``: una tecla que sigue apretada al volver de la pausa
    no salta nada.
    '''

    player : Player
    dummy : PracticeDummy
    prompt : TutorialPrompt
    input : InputState
    session : GameSession
    pause : Callable[[], None]
    sounds : SoundLibrary
    steps : tuple[TutorialStep, ...]
    index : int
    finished : bool
    wait : Timer
    elapsed : float
    hold : float
    holding : bool
    _origin_x : float
    _polls : dict[TutorialSignal, Callable[[], bool]]

    def __init__(
            self,
            player : Player,
            dummy : PracticeDummy,
            prompt : TutorialPrompt,
            input_state : InputState,
            session : GameSession,
            pause : Callable[[], None],
            steps : tuple[TutorialStep, ...] | None = None,
            sounds : SoundLibrary | None = None
        ) -> None:
        self.player = player
        self.dummy = dummy
        self.prompt = prompt
        self.input = input_state
        self.session = session
        self.pause = pause
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.steps = steps if steps is not None else TutorialSteps.default()
        self.index = 0
        self.finished = False
        self.wait = Timer(Config.TUTORIAL_STEP_PAUSE)
        self.elapsed = 0.0
        self.hold = 0.0
        self.holding = False
        self._origin_x = player.position.x
        self._polls = {
            TutorialSignal.MOVED: self._moved_enough,
            TutorialSignal.CHORDED: lambda: self.input.was_pressed(Action.CHORD),
        }
        player.controller.subscribe(self._on_movement)
        player.controller.parry.subscribe(self._on_parry)
        player.controller.charge.subscribe(self._on_wave)
        dummy.subscribe(self._on_struck)
        self._activate()

    @classmethod
    def attach(cls, level : TutorialHost, flow : GameFlow, sounds : SoundLibrary | None = None) -> TutorialSystem:
        '''Arma el tutorial en ``level``: el atril en el mundo, el cartel en el HUD y el sistema.'''
        dummy = PracticeDummy(flow.assets, level.tutorial_stand, level.player)
        prompt = TutorialPrompt(flow.assets, flow.text, flow.input.bindings)
        system = cls(level.player, dummy, prompt, flow.input, flow.session, flow.pause_now, sounds=sounds)
        level.world.add(dummy)
        level.world.hud.layers.append(prompt)
        level.world.add_system(system)
        flow.session.tutorial = system
        return system

    @property
    def current(self) -> TutorialStep:
        return self.steps[self.index]

    def intercept_back(self) -> bool:
        '''``GameFlow.pause`` lo llama al apretar la tecla de atrás: ``True`` si el tutorial se hace cargo
        (la pausa se decide al soltar) y ``False`` si ya terminó.'''
        if self.finished:
            return False
        self.holding = True
        self.hold = 0.0
        return True

    def finish(self) -> None:
        '''Termina el tutorial (completo o saltado): no vuelve a aparecer en esta partida.'''
        if self.finished:
            return
        self.finished = True
        self.holding = False
        self.session.tutorial_done = True
        self.session.tutorial = None
        self.prompt.clear()
        self.dummy.highlighted = False
        self.dummy.stop_pulsing()
        self.dummy.kill()

    @override
    def update(self, dt : float, world : World) -> None:
        if self.finished:
            if self in world.systems:
                world.systems.remove(self)
            return
        self._tick_back(dt)
        if self.finished:
            return
        if self.player.position.x > Config.TUTORIAL_LENGTH:
            self.finish()
            return
        if self.wait.active:
            self.wait.update(dt)
            if not self.wait.active:
                self._advance()
            return
        self.elapsed += dt
        poll = self._polls.get(self.current.signal)
        if poll is not None and poll():
            self._complete()
        elif self.current.timeout is not None and self.elapsed >= self.current.timeout:
            self.finish()

    def _tick_back(self, dt : float) -> None:
        if not self.holding:
            return
        if self.input.is_held(Action.BACK):
            self.hold += dt
            self.prompt.skip_progress = self.hold / Config.TUTORIAL_SKIP_HOLD
            if self.hold >= Config.TUTORIAL_SKIP_HOLD:
                self.finish()
            return
        self.holding = False
        self.prompt.skip_progress = 0.0
        self.pause()

    def _activate(self) -> None:
        step = self.current
        self.elapsed = 0.0
        self._origin_x = self.player.position.x
        self.prompt.show(step, self.index + 1, len(self.steps))
        self.dummy.highlighted = step.signal in (TutorialSignal.STRUCK, TutorialSignal.PARRIED)
        if step.provoke:
            self.dummy.start_pulsing()

    def _advance(self) -> None:
        self.index += 1
        if self.index >= len(self.steps):
            self.finish()
        else:
            self._activate()

    def _complete(self) -> None:
        self.sounds.play(SoundCue.TUTORIAL_OK)
        self.prompt.complete()
        self.dummy.highlighted = False
        self.dummy.stop_pulsing()
        self.wait.start()

    def _notify(self, signal : TutorialSignal) -> None:
        if self.finished or self.wait.active or signal is not self.current.signal:
            return
        self._complete()

    def _moved_enough(self) -> bool:
        return abs(self.player.position.x - self._origin_x) >= Config.TUTORIAL_MOVE_DISTANCE

    def _on_movement(self, event : MovementEvent) -> None:
        signal = {
            MovementEvent.JUMPED: TutorialSignal.JUMPED,
            MovementEvent.THROWN: TutorialSignal.THROWN,
            MovementEvent.DASHED: TutorialSignal.DASHED,
        }.get(event)
        if signal is not None:
            self._notify(signal)

    def _on_parry(self, event : ParryEvent) -> None:
        if event is ParryEvent.SUCCEEDED:
            self._notify(TutorialSignal.PARRIED)

    def _on_wave(self, fired : WaveFired) -> None:
        self._notify(TutorialSignal.WAVED)

    def _on_struck(self, attack : Attack) -> None:
        self._notify(TutorialSignal.STRUCK)
