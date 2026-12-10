from collections.abc import Callable

from pygame.event import Event

from distortium.render.renderer import Renderer
from distortium.scenes.scene import Scene
from distortium.scenes.transition import Transition

SceneFactory = Callable[[], Scene]


class SceneManager:
    '''Tiene la escena activa y hace los cambios de escena, con o sin transición.

    Las escenas viven en una pila (``stack``): la de arriba es la activa y la única que recibe
    eventos y pasos. ``change`` reemplaza la pila entera por la escena nueva; ``push``/``pop`` dejan
    preparada la pausa (una escena encima del juego, que queda congelado debajo). Se dibuja desde la escena opaca más
    alta hacia arriba (``Scene.OPAQUE``) y la transición, encima de todo.

    ``change`` recibe una fábrica y no una escena ya hecha: la escena nueva se construye recién cuando
    la transición lo decide (en un fundido, con la pantalla cubierta). Mientras hay una transición en
    curso no se aceptan otros cambios (morir y completar el nivel en el mismo instante, por ejemplo).
    '''

    stack : list[Scene]
    transition : Transition | None
    _loaded : bool              # se construyó una escena desde la última vez que se preguntó

    def __init__(self) -> None:
        self.stack = []
        self.transition = None
        self._loaded = False

    @property
    def current(self) -> Scene | None:
        return self.stack[-1] if self.stack else None

    @property
    def transitioning(self) -> bool:
        return self.transition is not None

    # ------------------------------------------------------------------ cambios

    def change(self, factory : SceneFactory, transition : Transition | None = None) -> bool:
        '''Reemplaza todas las escenas por la que construya ``factory``.

        Sin ``transition`` el cambio es inmediato: solo para usar fuera de un ``update`` (al arrancar
        el juego). Devuelve ``False`` si se ignoró porque ya había una transición en curso.
        '''
        if self.transition is not None:
            return False
        if transition is None:
            self._replace(factory)
            return True
        self.transition = transition
        transition.start(lambda: self._replace(factory))
        return True

    def push(self, scene : Scene) -> None:
        '''Apila ``scene`` encima de la activa (que queda congelada). Inmediato.'''
        self.stack.append(scene)
        scene.enter()

    def pop(self) -> None:
        '''Saca la escena activa y vuelve a la de abajo. Inmediato.'''
        if self.stack:
            self.stack.pop().exit()

    def take_loaded(self) -> bool:
        '''¿Se construyó una escena desde la última consulta? (el bucle descarta el tiempo de carga)'''
        loaded, self._loaded = self._loaded, False
        return loaded

    # ------------------------------------------------------------------ bucle

    def handle_event(self, event : Event) -> None:
        scene = self.current
        if scene is not None and (self.transition is None or not self.transition.blocks_input):
            scene.handle_event(event)

    def update(self, dt : float) -> None:
        transition = self.transition
        if transition is not None:
            transition.update(dt)           # puede construir la escena nueva
        scene = self.current
        if scene is not None:
            scene.input_enabled = transition is None or not transition.blocks_input
            scene.update(dt)
        if transition is not None and transition.finished:
            self.transition = None
            if scene is not None:
                scene.input_enabled = True

    def draw(self, renderer : Renderer) -> None:
        for scene in self._visible():
            scene.draw(renderer)
        if self.transition is not None:
            self.transition.draw(renderer)

    # ------------------------------------------------------------------ ayudas

    def _replace(self, factory : SceneFactory) -> None:
        while self.stack:
            self.stack.pop().exit()
        scene = factory()
        self.stack.append(scene)
        scene.enter()
        self._loaded = True

    def _visible(self) -> list[Scene]:
        '''Las escenas a dibujar, de abajo hacia arriba: desde la opaca más alta.'''
        start = 0
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index].OPAQUE:
                start = index
                break
        return self.stack[start:]
