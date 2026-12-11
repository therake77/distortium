from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_feedback import ChestFeedback
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import MistEffect, RingEffect
from distortium.physics.body import Body
from distortium.render.renderer import Color

if TYPE_CHECKING:
    from distortium.render.renderer import Renderer
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class TelegraphGlint(Entity):
    '''El destello de aviso sobre la boca del cofre: dorado si lo que viene se puede rebatir, rojo si hay
    que esquivarlo. Gira un poco y se apaga en ``lifetime`` s. La imagen es ``ChestSprites.telegraph``
    (blanca), teñida con ``color``.'''

    DRAW_LAYER : int = 42
    ALPHA_STEP : int = 15           # opacidad cuantizada: el backend pygame guarda una versión por valor
    SPIN : float = 36.0             # grados que gira en toda su vida
    SPIN_STEP : float = 2.0

    image : Surface
    color : Color
    lifetime : float
    time : float

    def __init__(self, image : Surface, center : Vector2, color : Color, lifetime : float) -> None:
        super().__init__(Vector2(center))
        self.image = image
        self.color = color
        self.lifetime = lifetime
        self.time = 0.0

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = min(self.time / max(1e-6, self.lifetime), 1.0)
        step = self.ALPHA_STEP
        alpha = round(255 * (1.0 - k * k) / step) * step
        if alpha <= 0:
            return
        corner = self.position - camera_offset - Vector2(self.image.get_size()) / 2
        angle = round(k * self.SPIN / self.SPIN_STEP) * self.SPIN_STEP
        renderer.draw(self.image, Vector2(round(corner.x), round(corner.y)), angle=angle, alpha=alpha, tint=self.color)


class GemMark(FloorMark):
    '''La marca roja donde va a caer una gema: la misma marca del suelo de los pilares del tigre, teñida
    de rojo y latiendo agitada desde el principio.'''

    COLOR : Color = T.TELEGRAPH_RED[:3]

    def __init__(self, vfx : VfxLibrary, center_x : float, floor_y : float) -> None:
        super().__init__(vfx, center_x, floor_y)
        self.agitation = 1.0


class GemRainTally:
    '''La cuenta de una lluvia de gemas: cada gema avisa al romperse (``GEM_BROKE``) y al salir del mundo, y cuando
    sale la última la lluvia terminó (``GEM_RAIN_ENDED``), se hayan roto o las haya limpiado la pelea.'''

    pending : int
    emit : Callable[[ChestEvent], None]

    def __init__(self, count : int, emit : Callable[[ChestEvent], None]) -> None:
        self.pending = count
        self.emit = emit

    def broke(self) -> None:
        self.emit(ChestEvent.GEM_BROKE)

    def gone(self) -> None:
        self.pending -= 1
        if self.pending == 0:
            self.emit(ChestEvent.GEM_RAIN_ENDED)


class GemDecoy(Entity):
    '''Gema señuelo de la lluvia del cofre: cae recto sobre su marca roja (``GemMark``) y se rompe al
    tocar el suelo o al jugador, al que daña. No se puede rebatir (aviso rojo: hay que esquivarla).

    Es falsa: golpearla no hace nada (``IGNORED``: suena opaco). Brilla con un destello rojo que late.
    '''

    DRAW_LAYER : int = 28
    BLINK : float = 0.12            # s de cada medio latido del destello
    GLINT_ALPHA : tuple[int, int] = (180, 105)

    target : Entity
    floor_y : float
    image : Surface
    glint : Surface
    mark : GemMark
    strike : Strike
    tally : GemRainTally | None
    time : float

    def __init__(
            self,
            vfx : VfxLibrary,
            image : Surface,
            glint : Surface,
            center_x : float,
            floor_y : float,
            target : Entity,
            delay : float = 0.0,
            tally : GemRainTally | None = None
        ) -> None:
        size = Vector2(T.GEM_SIZE)
        top = floor_y - T.GEM_SPAWN_HEIGHT - delay * T.GEM_FALL_SPEED     # la demora es altura extra
        # El cuerpo solo da el tamaño (hitbox): la gema cae recto a velocidad fija, sin física
        super().__init__(Vector2(center_x - size.x / 2, top), body=Body(size=size, gravity_scale=0.0), team=Team.ENEMY)
        self.target = target
        self.floor_y = floor_y
        self.image = image
        self.glint = glint
        self.mark = GemMark(vfx, center_x, floor_y)
        self.strike = Strike(Team.ENEMY, self._attack)
        self.tally = tally
        self.time = 0.0

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.alive else None

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        '''Lo falso no resuena: golpearla no le hace nada.'''
        return HitResult.IGNORED

    def place_mark(self, world : World) -> None:
        '''Pone la marca roja en el suelo (al aparecer la gema).'''
        world.add(self.mark)

    @override
    def kill(self) -> None:
        if self.alive and self.tally is not None:
            self.tally.gone()
        super().kill()

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        self.position.y += T.GEM_FALL_SPEED * dt
        world.impact(ChestFeedback.GEM_RAIN, self.center)
        if self.target.alive and self.rect.colliderect(self.target.rect):
            self.strike.hit(self.target)
            self._shatter(world)
        elif self.rect.bottom >= self.floor_y:
            self.position.y = self.floor_y - self.rect.height
            self._shatter(world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        center = self.center - camera_offset
        gem = center - Vector2(self.image.get_size()) / 2
        renderer.draw(self.image, Vector2(round(gem.x), round(gem.y)))
        glint = center - Vector2(self.glint.get_size()) / 2
        alpha = self.GLINT_ALPHA[int(self.time / self.BLINK) % 2]
        renderer.draw(self.glint, Vector2(round(glint.x), round(glint.y)), alpha=alpha, tint=T.TELEGRAPH_RED)

    def _attack(self) -> Attack:
        return Attack(origin=Vector2(self.center), parryable=False, source=self, damage=T.GEM_DAMAGE,
                      knockback=Vector2(T.GEM_KNOCKBACK))

    def _shatter(self, world : World) -> None:
        '''Se rompe: anillo y polvo rojos, y se lleva su marca.'''
        point = Vector2(self.center.x, min(self.floor_y - 4.0, self.center.y))
        world.add(RingEffect(world.vfx, point, 6, 30, 0.24, T.TELEGRAPH_RED, width=2, frames=6))
        world.add(MistEffect(world.vfx, point, 6, 22, 0.28, T.TELEGRAPH_RED, velocity=Vector2(0.0, -25.0), frames=5))
        world.impact(ChestFeedback.GEM_IMPACT, point)
        if self.tally is not None:
            self.tally.broke()
        self.mark.kill()
        self.kill()
