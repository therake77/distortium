from __future__ import annotations

import weakref
from collections.abc import Callable
from typing import Any, ClassVar

from pygame import Surface, Vector2


class Texture:
    '''Proxy de una imagen para el renderer.

    El juego sigue generando y cargando ``Surface``s como siempre. ``Texture`` las envuelve y
    guarda, por backend, el recurso que ese backend necesite (una caché de rotaciones en
    pygame, una textura de GPU en OpenGL...). Ese recurso se crea la primera vez que se pide
    (carga perezosa), así ninguna imagen se sube a la GPU si nunca se dibuja.

    ``Texture.of(surface)`` devuelve siempre el mismo proxy para la misma ``Surface``.

    Vida: el proxy NO mantiene viva a su ``Surface`` (la guarda con una referencia débil). El
    registro también es débil, así que cuando el juego suelta una ``Surface`` desaparecen ella,
    su proxy y los recursos de backend que colgaban de él. Por eso esos recursos tampoco deben
    guardar la ``Surface`` con referencias fuertes. Quien dibuja con una ``Texture`` debe
    conservar su ``Surface`` (el juego ya lo hace: la guardan sus ``Graphic``, capas, etc.).
    '''

    _registry : ClassVar[weakref.WeakKeyDictionary[Surface, Texture]] = weakref.WeakKeyDictionary()

    _surface : weakref.ref[Surface]
    _handles : dict[str, Any]

    def __init__(self, surface : Surface) -> None:
        self._surface = weakref.ref(surface)
        self._handles = {}

    @classmethod
    def of(cls, image : Surface | Texture) -> Texture:
        '''El proxy de ``image`` (si ya es una ``Texture`` se devuelve tal cual).'''
        if isinstance(image, Texture):
            return image
        texture = cls._registry.get(image)
        if texture is None:
            texture = cls(image)
            cls._registry[image] = texture
        return texture

    @property
    def surface(self) -> Surface:
        surface = self._surface()
        if surface is None:
            raise ReferenceError("[Texture]: la Surface de este proxy ya no existe (hay que conservarla mientras se dibuja)")
        return surface

    @property
    def alive(self) -> bool:
        '''``False`` si su ``Surface`` ya fue liberada.'''
        return self._surface() is not None

    @property
    def size(self) -> Vector2:
        return Vector2(self.surface.get_size())

    def handle(self, backend : str, create : Callable[[Surface], Any]) -> Any:
        '''El recurso de ``backend`` para esta imagen; lo crea con ``create`` la primera vez.'''
        if backend not in self._handles:
            self._handles[backend] = create(self.surface)
        return self._handles[backend]

    def invalidate(self) -> None:
        '''Descarta los recursos de todos los backends (llamar si se dibujó sobre ``surface``).'''
        self._handles.clear()

    def discard(self, backend : str) -> None:
        '''Olvida el recurso de un solo backend (por ejemplo, porque ese backend se cerró).'''
        self._handles.pop(backend, None)

    @classmethod
    def discard_backend(cls, backend : str) -> None:
        '''Olvida el recurso de ``backend`` en todos los proxies registrados.'''
        for texture in list(cls._registry.values()):
            texture.discard(backend)

    @classmethod
    def registered(cls) -> int:
        '''Cantidad de proxies vivos en el registro (para pruebas y depuración).'''
        return len(cls._registry)
