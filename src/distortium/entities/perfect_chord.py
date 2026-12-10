from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike
from distortium.entities.effects import RingEffect
from distortium.entities.projectile_cancel import cancel_projectile
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.vfx.particles.particle_tuning import ParticleTuning

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class PerfectChord(Entity):
    '''Acorde perfecto: onda radial que golpea una sola vez a todo lo que cubre ``CHORD_RADIUS``.

    Su ``Attack`` es ``resonant`` (atraviesa las puertas de daño de los jefes) y no se puede rebatir.
    Aturde con ``stun`` a quien lo tenga y borra los proyectiles enemigos dentro del radio.
    '''

    DRAW_LAYER : int = 40
    COLOR : Color = (242, 206, 116, 250)
    LIFETIME : float = 0.35
    RING_FRAMES : int = 8

    vfx : VfxLibrary
    origin : Vector2
    source : Entity
    strike : Strike
    life : Timer
    _fired : bool

    def __init__(self, vfx : VfxLibrary, origin : Vector2, source : Entity) -> None:
        super().__init__(Vector2(origin), team=source.team)
        self.vfx = vfx
        self.origin = Vector2(origin)
        self.source = source
        self.strike = Strike(self.team, self._build_attack)
        self.life = Timer(self.LIFETIME)
        self.life.start()
        self._fired = False

    def reaches(self, point : Vector2, box : Rect | None = None) -> bool:
        radius_sq = Config.CHORD_RADIUS ** 2
        if box is None:
            return (point - self.origin).length_squared() <= radius_sq
        cx = max(float(box.left), min(self.origin.x, float(box.right)))
        cy = max(float(box.top), min(self.origin.y, float(box.bottom)))
        return (cx - self.origin.x) ** 2 + (cy - self.origin.y) ** 2 <= radius_sq

    @override
    def update(self, dt : float, world : World) -> None:
        if not self._fired:
            self._fired = True
            self._fire(world)
        self.life.update(dt)
        if not self.life.active:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        pass

    def _fire(self, world : World) -> None:
        for entity in list(world.entities):
            if entity is self or not entity.alive or entity.team == self.team:
                continue
            if cancel_projectile(entity, self, world, self.reaches):
                continue
            box = entity.hurtbox
            if box is None or not self.reaches(Vector2(entity.center), box):
                continue
            if self.strike.hit(entity).landed:
                stun = getattr(entity, "stun", None)
                if callable(stun):
                    stun(Config.CHORD_STUN)
        radius = round(Config.CHORD_RADIUS)
        for start, end, width in ((20, radius, 4), (10, round(radius * 0.7), 2)):
            world.add(RingEffect(world.vfx, Vector2(self.origin), start, end, self.LIFETIME, self.COLOR, width=width, frames=self.RING_FRAMES))
        world.particles.burst(ParticleTuning.WAVE, Vector2(self.origin), self.COLOR[:3])
        world.freeze(Config.HIT_STOP * 2)
        world.shake(Config.HIT_SHAKE * 3)

    def _build_attack(self) -> Attack:
        return Attack(
            origin=Vector2(self.origin),
            parryable=False,
            resonant=True,
            source=self.source,
            damage=Config.CHORD_DAMAGE,
        )
