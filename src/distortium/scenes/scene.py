from abc import ABC, abstractmethod

from pygame.event import Event

from distortium.render.renderer import Renderer


class Scene(ABC):
    '''Una pantalla del juego: el juego en sí, y más adelante el menú principal, la pausa o el game over.

    Es el patrón State a nivel de juego: ``SceneManager`` tiene la escena activa y le pasa los eventos,
    los pasos de simulación y el dibujo. El ciclo de vida es ``enter`` (al quedar activa) -> muchos
    ``update``/``draw`` -> ``exit`` (al salir).

    ``update`` recibe un paso fijo (``Config.FIXED_DT``). ``input_enabled`` lo maneja el
    ``SceneManager``: es False mientras hay una transición en curso, y la escena no debe dejar que la
    entrada actúe.

    ``OPAQUE``: si tapa por completo a las escenas de abajo en la pila. Una pausa semitransparente
    sería ``False`` y dejaría ver el juego congelado debajo.
    '''

    OPAQUE : bool = True

    input_enabled : bool

    def __init__(self) -> None:
        self.input_enabled = True

    def enter(self) -> None:
        '''Pasa a ser la escena activa (ya construida).'''

    def exit(self) -> None:
        '''Deja de ser la escena activa: soltar lo que haga falta.'''

    def handle_event(self, event : Event) -> None:
        '''Un evento de pygame que el juego no consumió (los globales, como salir, no llegan).'''

    @abstractmethod
    def update(self, dt : float) -> None:
        pass

    @abstractmethod
    def draw(self, renderer : Renderer) -> None:
        pass
