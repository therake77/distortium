from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.shared.graphics import Graphic

if TYPE_CHECKING:
    from distortium.entities.base import Entity


class Visual(ABC):
    '''Componente que sabe dibujar una entidad.

    ``update`` recibe la entidad para leer lo que necesite (``facing``, contactos, velocidad...).
    ``draw`` recibe la posición en pantalla de la esquina superior izquierda de la hitbox.
    ``alpha`` (0-255): opacidad con la que se dibuja; la entidad la cambia (parpadeo, desvanecerse).
    '''

    alpha : int = 255

    @abstractmethod
    def update(self, dt : float, entity : Entity) -> None:
        pass

    @abstractmethod
    def draw(self, renderer : Renderer, screen_pos : Vector2) -> None:
        pass

    def set_part_hidden(self, part : str, hidden : bool) -> None:
        '''Oculta o muestra una pieza por su nombre (un hueso del esqueleto). Por defecto no hace nada: un
        visual de una sola imagen no tiene piezas.'''


class GraphicVisual(Visual):
    '''Visual que envuelve un ``Graphic`` (imagen fija o animación).

    El dibujo se asume mirando a la derecha y se refleja cuando ``entity.facing`` es -1.
    ``offset`` desplaza el dibujo respecto de la esquina de la hitbox (útil si el sprite
    es más grande que la hitbox).
    '''

    graphic : Graphic
    offset : Vector2
    time : float
    flip_x : bool

    def __init__(self, graphic : Graphic, offset : Vector2 | None = None) -> None:
        self.graphic = graphic
        # Copia propia: evita compartir (y modificar) un mismo Vector2 entre visuales
        self.offset = Vector2(offset) if offset is not None else Vector2(0, 0)
        self.time = 0.0
        self.flip_x = False

    @override
    def update(self, dt : float, entity : Entity) -> None:
        self.time += dt
        self.flip_x = entity.facing < 0

    @override
    def draw(self, renderer : Renderer, screen_pos : Vector2) -> None:
        # El espejado lo resuelve (y cachea) el renderer, en vez de crear una imagen nueva cada frame
        renderer.draw(self.graphic.frame_at(self.time), screen_pos + self.offset, flip_x=self.flip_x, alpha=self.alpha)


class StateResolver:
    '''Traduce ``entity.state`` al estado que un visual sabe dibujar.

    Si el visual no tiene ese estado se usa el de ``fallbacks`` (si lo tiene) y si no ``default``. Así
    se pueden agregar estados nuevos al juego antes de tener su animación. Lo comparten todos los
    visuales por estado (hoja de frames, esqueleto...), así la regla vive en un solo lugar.
    '''

    available : frozenset[str]
    fallbacks : dict[str, str]
    default : str

    def __init__(self, available : frozenset[str], default : str, fallbacks : dict[str, str] | None = None) -> None:
        if default not in available:
            raise ValueError(f"[StateResolver]: el estado por defecto {default!r} no está entre {sorted(available)}")
        self.available = available
        self.default = default
        self.fallbacks = dict(fallbacks) if fallbacks is not None else {}

    def resolve(self, state : str) -> str:
        if state in self.available:
            return state
        fallback = self.fallbacks.get(state)
        return fallback if fallback in self.available else self.default


class StateVisual(GraphicVisual):
    '''``GraphicVisual`` con varios ``Graphic``, uno por estado ("idle", "run", ...).

    El ``StateResolver`` decide qué gráfico corresponde a ``entity.state``.
    Al cambiar de estado la animación arranca desde su primer cuadro.
    '''

    graphics : dict[str, Graphic]
    resolver : StateResolver
    state : str

    def __init__(self, graphics : dict[str, Graphic], resolver : StateResolver, offset : Vector2 | None = None) -> None:
        super().__init__(graphics[resolver.default], offset)
        self.graphics = graphics
        self.resolver = resolver
        self.state = resolver.default

    @override
    def update(self, dt : float, entity : Entity) -> None:
        new_state = self.resolver.resolve(entity.state)
        if new_state != self.state:
            self.state = new_state
            self.graphic = self.graphics[new_state]
            self.time = 0.0
        super().update(dt, entity)
