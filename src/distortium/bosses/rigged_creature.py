from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.animation.animator import Animator
from distortium.animation.clip import AnimationClip
from distortium.animation.skeleton import Skeleton
from distortium.entities.base import Entity
from distortium.entities.combat import Team
from distortium.entities.health import Health, HealthEvent
from distortium.entities.skeleton_visual import SkeletonVisual
from distortium.entities.visual import StateResolver
from distortium.physics.body import Body
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.world.base import World


@dataclass(frozen=True)
class ArenaBounds:
    '''Dónde puede moverse un jefe: bordes horizontales y la altura del suelo (en el mundo).'''

    left : float
    right : float
    floor_y : float

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    def clamp_x(self, x : float, margin : float = 0.0) -> float:
        return max(self.left + margin, min(self.right - margin, x))


class RiggedCreature(Entity):
    '''Criatura enemiga animada con un esqueleto por piezas (los jefes y sus esbirros).

    Reúne lo que comparten: el ``SkeletonVisual`` con sus clips, ``play`` para arrancar un clip desde
    el principio (aunque sea el mismo que ya suena, p. ej. dos zarpazos seguidos), el parpadeo al
    recibir daño (``FLICKER_ALPHA``: estos enemigos no sangran, se deshacen) y ``opacity`` para
    desvanecerse al morir o disolverse.

    ``world`` es el mundo del último ``update``: los estados lo usan para sumar efectos y golpear.
    '''

    FLICKER_TIME : float = 0.18
    FLICKER_ALPHA : float = 0.45        # opacidad relativa en la mitad "apagada" del parpadeo
    FLICKER_PERIOD : float = 0.06

    skeleton_visual : SkeletonVisual
    opacity : float                     # 0..1, multiplica la opacidad del dibujo
    flicker : Timer
    world : World | None

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            clips : dict[str, AnimationClip],
            initial_clip : str,
            body : Body,
            health : Health | None = None,
            forward : float = 0.0,
            team : Team = Team.ENEMY,
            facing : int = 1
        ) -> None:
        resolver = StateResolver(frozenset(clips), initial_clip)
        visual = SkeletonVisual(skeleton, Animator(clips, initial_clip), resolver,
                                Vector2(body.size.x / 2, body.size.y), forward)
        super().__init__(position, body=body, visual=visual, health=health, team=team, facing=facing)
        self.skeleton_visual = visual
        self.state = initial_clip
        self.opacity = 1.0
        self.flicker = Timer(self.FLICKER_TIME)
        self.world = None
        if health is not None:
            health.subscribe(self._on_health)

    def play(self, clip : str, restart : bool = True) -> None:
        '''Pasa al clip ``clip`` (y lo deja como ``state``); con ``restart`` empieza de cero aunque ya sonara.'''
        self.state = clip
        self.skeleton_visual.animator.play(clip, restart=restart)

    @property
    def clip_time(self) -> float:
        return self.skeleton_visual.animator.time

    def part_point(self, part : str, point : tuple[float, float]) -> Vector2:
        '''Un punto de una pieza del esqueleto (medido en su PNG original) en el mundo; el centro si no existe.'''
        found = self.skeleton_visual.locate(self, part, point)
        return found[0] if found is not None else Vector2(self.center)

    def face(self, x : float) -> None:
        '''Mira hacia la coordenada ``x`` del mundo.'''
        if abs(x - self.center.x) > 1:
            self.facing = 1 if x > self.center.x else -1

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.flicker.update(dt)
        super().update(dt, world)
        self.skeleton_visual.alpha = self._alpha()

    def _alpha(self) -> int:
        k = self.opacity
        if self.flicker.active:
            on = int(self.flicker.remaining / self.FLICKER_PERIOD) % 2 == 0
            k *= 1.0 if on else self.FLICKER_ALPHA
        # Cuantizado: el backend pygame no genera una versión por cada valor de alfa
        return max(0, min(255, round(k * 255 / 15) * 15))

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.flicker.start()
