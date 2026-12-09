from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import override

from distortium.render.renderer import Renderer


class Transition(ABC):
    '''Cómo se pasa de una escena a otra (patrón Strategy): un corte seco, un fundido...

    ``SceneManager`` la arranca con ``start(swap)``. La transición decide cuándo llamar ``swap``
    (que construye la escena nueva y descarta la vieja), lo hace una sola vez con ``_swap_now`` y
    dibuja encima de todo lo que haga falta. Mientras dura, la escena no recibe entrada si
    ``blocks_input``. Termina cuando ``finished``.
    '''

    _swap : Callable[[], None] | None
    swapped : bool

    def __init__(self) -> None:
        self._swap = None
        self.swapped = False

    def start(self, swap : Callable[[], None]) -> None:
        self._swap = swap
        self.swapped = False

    @property
    def blocks_input(self) -> bool:
        return True

    @property
    @abstractmethod
    def finished(self) -> bool:
        pass

    @abstractmethod
    def update(self, dt : float) -> None:
        pass

    def draw(self, renderer : Renderer) -> None:
        '''Lo que la transición pinta encima de la escena (en coordenadas de pantalla).'''

    def _swap_now(self) -> None:
        if self.swapped:
            return
        self.swapped = True
        swap, self._swap = self._swap, None
        if swap is not None:
            swap()


class CutTransition(Transition):
    '''Corte seco: cambia de escena en el siguiente paso, sin dibujar nada.'''

    @property
    @override
    def finished(self) -> bool:
        return self.swapped

    @override
    def update(self, dt : float) -> None:
        self._swap_now()
