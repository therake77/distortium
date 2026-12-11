from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.animation.animator import Animator
from distortium.animation.skeleton import Skeleton
from distortium.entities.visual import StateResolver, Visual
from distortium.render.renderer import Renderer

if TYPE_CHECKING:
    from distortium.entities.base import Entity


class SkeletonVisual(Visual):
    '''Visual por piezas: un ``Skeleton`` animado por un ``Animator``, un clip por estado.

    Igual que ``StateVisual``, el ``StateResolver`` traduce ``entity.state`` al clip a reproducir; al
    cambiar de clip el ``Animator`` funde las poses. Mirando a la izquierda se espeja el esqueleto
    entero.

    ``ground`` es dónde va el origen del modelo (el suelo bajo el personaje) respecto de la esquina
    superior izquierda de la hitbox: normalmente el centro de su borde inferior, así los pies quedan
    apoyados en la base de la hitbox. ``forward``: px que el modelo se corre hacia donde mira (sirve
    cuando la silueta no está centrada en el cuerpo, como un cuadrúpedo con una cola larga).

    ``hidden``: nombres de los huesos que no se dibujan (``set_part_hidden``); el personaje lo usa, por
    ejemplo, para esconder el arma mientras ataca.
    '''

    skeleton : Skeleton
    animator : Animator
    resolver : StateResolver
    ground : Vector2
    forward : float
    flip_x : bool
    hidden : set[str]

    def __init__(
            self,
            skeleton : Skeleton,
            animator : Animator,
            resolver : StateResolver,
            ground : Vector2,
            forward : float = 0.0
        ) -> None:
        self.skeleton = skeleton
        self.animator = animator
        self.resolver = resolver
        self.ground = Vector2(ground)
        self.forward = forward
        self.flip_x = False
        self.hidden = set()

    @override
    def update(self, dt : float, entity : Entity) -> None:
        self.animator.play(self.resolver.resolve(entity.state))
        self.animator.update(dt)
        self.flip_x = entity.facing < 0

    @override
    def set_part_hidden(self, part : str, hidden : bool) -> None:
        if hidden:
            self.hidden.add(part)
        else:
            self.hidden.discard(part)

    def locate(self, entity : Entity, part : str, point : tuple[float, float]) -> tuple[Vector2, float] | None:
        '''Dónde está ahora ``point`` (medido en el PNG original de la pieza ``part``) en el MUNDO, y el
        ángulo de la pieza en pantalla (ya espejado si mira a la izquierda). Sirve para que un efecto
        siga una parte del cuerpo: los ojos del tigre, la punta del diapasón.'''
        found = self.skeleton.locate(self.animator.pose, part, point)
        if found is None:
            return None
        local, angle = found
        sign = -1 if self.flip_x else 1
        origin = entity.position + self.ground + Vector2(sign * self.forward, 0)
        return Vector2(origin.x + sign * local.x, origin.y + local.y), sign * angle

    @override
    def draw(self, renderer : Renderer, screen_pos : Vector2) -> None:
        shift = Vector2(-self.forward if self.flip_x else self.forward, 0)
        self.skeleton.draw(renderer, screen_pos + self.ground + shift, self.animator.pose, flip_x=self.flip_x, alpha=self.alpha, hidden=self.hidden)
