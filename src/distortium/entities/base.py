from __future__ import annotations

from typing import TYPE_CHECKING

from pygame import Rect, Vector2

from distortium.physics.body import Body
from distortium.physics.solver import PhysicsSolver

if TYPE_CHECKING:
    from distortium.entities.brain import Brain
    from distortium.entities.visual import Visual
    from distortium.render.renderer import Renderer
    from distortium.world.base import World


class Entity:
    '''Entidad del mundo, armada por composición.

    La entidad guarda los datos compartidos (``position``, ``facing``, ``state``, ``alive``) y delega
    el resto en componentes opcionales. Cada componente se puede cambiar sin tocar los demás:

    - ``brain``: decide qué hacer. Escribe ``body.velocity``, ``facing`` y ``state``.
    - ``body``: física (hitbox, velocidad, contactos). La resuelve ``PhysicsSolver``.
    - ``visual``: cómo se dibuja.

    Orden de ``update``: brain -> física -> visual.

    Para sumar más componentes (health, weapon, ...): un atributo ``X | None`` nuevo y
    un paso más en ``update``. No hace falta tocar los componentes que ya existen.
    '''

    position : Vector2      # esquina superior izquierda de la hitbox, en coordenadas del mundo
    facing : int            # -1 mira a la izquierda, 1 mira a la derecha
    state : str             # qué está haciendo ("idle", "run"...): lo escribe el brain, lo lee el visual
    alive : bool            # kill() lo apaga; el World retira las entidades muertas
    body : Body | None
    brain : Brain | None
    visual : Visual | None

    def __init__(
            self,
            position : Vector2,
            body : Body | None = None,
            brain : Brain | None = None,
            visual : Visual | None = None,
            facing : int = 1
        ) -> None:
        # Copia propia: la física modifica ``position`` en el lugar y no debe afectar a quien la pasó
        self.position = Vector2(position)
        self.facing = facing
        self.state = "idle"
        self.alive = True
        self.body = body
        self.brain = brain
        self.visual = visual

    @property
    def rect(self) -> Rect:
        '''Hitbox entera en coordenadas del mundo (la misma que usa la física).'''
        if self.body is None:
            return Rect(int(self.position.x), int(self.position.y), 0, 0)
        return PhysicsSolver.hitbox(self.position, self.body)

    @property
    def center(self) -> Vector2:
        '''Centro de la hitbox en coordenadas del mundo.'''
        if self.body is None:
            return Vector2(self.position)
        return self.position + self.body.size / 2

    def update(self, dt : float, world : World) -> None:
        '''Un paso de simulación (dt fijo): brain -> física -> visual.'''
        if self.brain is not None:
            self.brain.update(dt, self, world)
        if self.body is not None:
            PhysicsSolver.step(self.position, self.body, dt, world.ground)
        if self.visual is not None:
            self.visual.update(dt, self)

    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.visual is None:
            return
        screen_pos = self.position - camera_offset
        # Posición entera en pantalla: evita que el sprite tiemble medio píxel respecto a los tiles
        self.visual.draw(renderer, Vector2(round(screen_pos.x), round(screen_pos.y)))

    def kill(self) -> None:
        '''Marca la entidad como muerta. El World la retira al terminar el paso de update.'''
        self.alive = False
