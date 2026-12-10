from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, cast, override

from pygame import Rect, Vector2

from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import RingEffect
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config
from distortium.vfx.particles.particle_tuning import ParticleTuning

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class WaveTier(StrEnum):
    '''Nivel de carga de la onda sonora del profesor.'''

    SHORT = "short"
    FULL = "full"
    TUNED = "tuned"


@dataclass(frozen=True)
class _WaveSpec:
    damage: int
    max_range: float
    wavefronts: int
    stun: float
    color: Color


class _ConeView:
    entities: list[Entity]

    def __init__(self, entities: list[Entity]) -> None:
        self.entities = entities


class SoundWave(Entity):
    '''Onda sonora en cono de 60° que daña, cancela susurros y aturde si está afinada.'''

    DRAW_LAYER: int = 40
    ALPHA_STEP: int = 15
    ARC_MARGIN: int = 2
    SPECS: ClassVar[dict[WaveTier, _WaveSpec]] = {
        WaveTier.SHORT: _WaveSpec(
            Config.WAVE_SHORT_DAMAGE,
            Config.WAVE_SHORT_RANGE,
            5,
            0.0,
            (228, 224, 218, 230),
        ),
        WaveTier.FULL: _WaveSpec(
            Config.WAVE_FULL_DAMAGE,
            Config.WAVE_FULL_RANGE,
            7,
            0.0,
            (246, 242, 232, 240),
        ),
        WaveTier.TUNED: _WaveSpec(
            Config.WAVE_TUNED_DAMAGE,
            Config.WAVE_TUNED_RANGE,
            9,
            Config.WAVE_TUNED_STUN,
            (242, 206, 116, 250),
        ),
    }

    vfx: VfxLibrary
    origin: Vector2
    direction: Vector2
    tier: WaveTier
    source: Entity | None
    speed: float
    max_range: float
    damage: int
    stun_duration: float
    wavefront_count: int
    color: Color
    radius: float
    angle: float
    strike: Strike
    _half_angle_rad: float
    _cos_half_angle: float

    def __init__(
        self,
        vfx: VfxLibrary,
        origin: Vector2,
        direction: Vector2,
        tier: WaveTier,
        source: Entity | None = None,
    ) -> None:
        team = source.team if source is not None else Team.PLAYER
        super().__init__(Vector2(origin), team=team)
        spec = self.SPECS[tier]
        self.vfx = vfx
        self.origin = Vector2(origin)
        self.direction = direction.normalize() if direction.length_squared() > 0 else Vector2(1, 0)
        self.tier = tier
        self.source = source
        self.speed = Config.WAVE_SPEED
        self.max_range = spec.max_range
        self.damage = spec.damage
        self.stun_duration = spec.stun
        self.wavefront_count = spec.wavefronts
        self.color = spec.color
        self.radius = 0.0
        self.angle = round(-math.degrees(math.atan2(self.direction.y, self.direction.x)) / 2) * 2
        self._half_angle_rad = math.radians(Config.WAVE_CONE_HALF_ANGLE)
        self._cos_half_angle = math.cos(self._half_angle_rad)
        self.strike = Strike(self.team, self._build_attack)

    @override
    def update(self, dt: float, world: World) -> None:
        self.radius = min(self.max_range, self.radius + self.speed * dt)
        bounding = self._bounding_rect()
        cone_targets: list[Entity] = []
        for entity in list(world.entities):
            if not entity.alive or entity.team == self.team:
                continue
            if self._try_cancel_projectile(entity, world):
                continue
            box = entity.hurtbox
            if box is not None and self.hits_point(entity.center, box):
                cone_targets.append(entity)

        for target, result in self.strike.sweep(bounding, cast("World", _ConeView(cone_targets))):
            if not result.landed:
                continue
            for ring in RingEffect.impact(world.vfx, Vector2(target.center), self.color):
                world.add(ring)
            if self.tier is WaveTier.TUNED:
                world.particles.burst(ParticleTuning.WAVE, Vector2(target.center), self.color[:3])
            world.freeze(Config.HIT_STOP)
            world.shake(Config.HIT_SHAKE)
            if self.stun_duration > 0.0:
                stun_fn = getattr(target, "stun", None)
                if callable(stun_fn):
                    stun_fn(self.stun_duration)

        if self.radius >= self.max_range:
            self.kill()

    @override
    def draw(self, renderer: Renderer, camera_offset: Vector2) -> None:
        if self.radius <= 0.0:
            return
        spacing = max(18.0, self.max_range / (self.wavefront_count * 2.2))
        progress = self.radius / max(1.0, self.max_range)
        for index in range(self.wavefront_count):
            front_dist = self.radius - index * spacing
            if front_dist <= 4.0:
                continue
            cone_half_w = max(24.0, front_dist * math.tan(self._half_angle_rad))
            height = max(24, round(cone_half_w / 24) * 24)
            front = self.vfx.shockwave(height)
            fade = max(0.15, 1.0 - progress * 0.85) * max(0.25, 1.0 - index / self.wavefront_count)
            alpha = round(255 * fade / self.ALPHA_STEP) * self.ALPHA_STEP
            if alpha <= 0:
                continue
            size = Vector2(front.get_size())
            arc_radius = size.x / 2 - self.ARC_MARGIN
            center = self.origin + self.direction * (front_dist - arc_radius) - camera_offset
            corner = center - size / 2
            renderer.draw(
                front,
                Vector2(round(corner.x), round(corner.y)),
                angle=self.angle,
                alpha=alpha,
                tint=self.color,
            )

    def _build_attack(self) -> Attack:
        return Attack(
            origin=Vector2(self.origin),
            parryable=False,
            source=self.source if self.source is not None else self,
            damage=self.damage,
        )

    def hits_point(self, point: Vector2, box: Rect | None = None) -> bool:
        if box is None:
            return self._point_in_cone(point)
        cx = max(float(box.left), min(self.origin.x, float(box.right)))
        cy = max(float(box.top), min(self.origin.y, float(box.bottom)))
        if (cx - self.origin.x) ** 2 + (cy - self.origin.y) ** 2 > self.radius * self.radius:
            return False
        samples = (
            point,
            Vector2(box.left, box.top),
            Vector2(box.right, box.top),
            Vector2(box.left, box.bottom),
            Vector2(box.right, box.bottom),
            Vector2(box.centerx, box.top),
            Vector2(box.centerx, box.bottom),
            Vector2(box.left, box.centery),
            Vector2(box.right, box.centery),
            Vector2(cx, cy),
        )
        return any(self._point_in_cone(sample) for sample in samples)

    def _point_in_cone(self, point: Vector2) -> bool:
        to_target = point - self.origin
        dist_sq = to_target.length_squared()
        if dist_sq <= 1e-6:
            return True
        dist = math.sqrt(dist_sq)
        if dist > self.radius:
            return False
        return to_target.dot(self.direction) / dist >= self._cos_half_angle - 1e-6

    def _bounding_rect(self) -> Rect:
        half_deg = Config.WAVE_CONE_HALF_ANGLE
        points = [
            self.origin,
            self.origin + self.direction.rotate(half_deg) * self.radius,
            self.origin + self.direction.rotate(-half_deg) * self.radius,
        ]
        for cardinal in (Vector2(1, 0), Vector2(-1, 0), Vector2(0, 1), Vector2(0, -1)):
            if cardinal.dot(self.direction) >= self._cos_half_angle:
                points.append(self.origin + cardinal * self.radius)
        xs = [p.x for p in points]
        ys = [p.y for p in points]
        left = math.floor(min(xs))
        top = math.floor(min(ys))
        right = math.ceil(max(xs))
        bottom = math.ceil(max(ys))
        return Rect(left, top, max(1, right - left), max(1, bottom - top))

    def _try_cancel_projectile(self, entity: Entity, world: World) -> bool:
        cancel_fn = getattr(entity, "cancel_by_wave", None)
        deflect_attr = getattr(entity, "deflects_wave", None)
        is_whisper = isinstance(entity, WhisperWave)
        if not is_whisper and not callable(cancel_fn) and not deflect_attr:
            return False
        box = getattr(entity, "area", None)
        if box is None:
            box = entity.hurtbox or entity.rect
        point = Vector2(box.center) if box.width > 0 and box.height > 0 else entity.center
        if not self.hits_point(point, box if box.width > 0 else None):
            return False
        if callable(cancel_fn):
            cancel_fn(self, world)
        elif callable(deflect_attr):
            deflect_attr(self, world)
        elif is_whisper:
            world.add(RingEffect(world.vfx, Vector2(entity.position), 6, 30, 0.25, entity.COLOR, width=2, frames=6))
            entity.kill()
        else:
            entity.kill()
        return True
