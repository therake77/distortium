from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, override

from distortium.shared.config import Config
from distortium.shared.timer import Timer


class ComboState(ABC):
    '''Estado interno de la cadena de golpes horizontales (patrón State).'''

    step: int

    @property
    def move_name(self) -> str | None:
        return None

    @property
    def in_move(self) -> bool:
        return False

    @abstractmethod
    def advance(self, chain: ComboChain) -> str:
        '''Pasa al siguiente golpe y devuelve el nombre del movimiento a ejecutar.'''

    @abstractmethod
    def on_move_finished(self, chain: ComboChain) -> None:
        '''Avisa que terminó el golpe actual para abrir o cerrar la ventana de enlace.'''

    @abstractmethod
    def update(self, chain: ComboChain, dt: float) -> None:
        '''Avanza el temporizador de reinicio cuando corresponde.'''


class _ReadyComboState(ComboState):
    step: int = 0

    @override
    def advance(self, chain: ComboChain) -> str:
        chain.timer.stop()
        chain._set_state(_StepComboState(1))
        return chain.MOVES[0]

    @override
    def on_move_finished(self, chain: ComboChain) -> None:
        pass

    @override
    def update(self, chain: ComboChain, dt: float) -> None:
        pass


class _StepComboState(ComboState):
    step: int
    _in_move: bool

    def __init__(self, step: int) -> None:
        self.step = step
        self._in_move = True

    @property
    @override
    def move_name(self) -> str:
        return ComboChain.MOVES[self.step - 1]

    @property
    @override
    def in_move(self) -> bool:
        return self._in_move

    @override
    def advance(self, chain: ComboChain) -> str:
        chain.timer.stop()
        next_step = 1 if self.step >= len(chain.MOVES) else self.step + 1
        chain._set_state(_StepComboState(next_step))
        return chain.MOVES[next_step - 1]

    @override
    def on_move_finished(self, chain: ComboChain) -> None:
        if self.step >= len(chain.MOVES):
            chain.reset()
            return
        self._in_move = False
        chain.timer.start(chain.reset_time)

    @override
    def update(self, chain: ComboChain, dt: float) -> None:
        if self._in_move:
            return
        chain.timer.update(dt)
        if not chain.timer.active:
            chain.reset()


class ComboChain:
    '''Cadena de 4 golpes horizontales: barrido, contrabarrido, golpe abajo y estocada final.'''

    MOVES: ClassVar[tuple[str, ...]] = ("combo_1", "combo_2", "combo_3", "combo_4")

    damages: tuple[int, ...]
    reset_time: float
    timer: Timer
    _state: ComboState

    def __init__(
        self,
        damages: tuple[int, ...] | None = None,
        reset_time: float | None = None,
    ) -> None:
        self.damages = damages if damages is not None else Config.COMBO_DAMAGES
        self.reset_time = Config.COMBO_RESET_TIME if reset_time is None else reset_time
        self.timer = Timer(self.reset_time)
        self._state = _ReadyComboState()

    @property
    def step(self) -> int:
        return self._state.step

    @property
    def current_move(self) -> str | None:
        return self._state.move_name

    @property
    def in_move(self) -> bool:
        return self._state.in_move

    @property
    def damage(self) -> int:
        if self._state.step <= 0:
            return self.damages[0]
        return self.damages[min(self._state.step - 1, len(self.damages) - 1)]

    def advance(self) -> str:
        return self._state.advance(self)

    def on_move_finished(self) -> None:
        self._state.on_move_finished(self)

    def update(self, dt: float) -> None:
        self._state.update(self, dt)

    def reset(self) -> None:
        self.timer.stop()
        self._state = _ReadyComboState()

    def _set_state(self, state: ComboState) -> None:
        self._state = state
