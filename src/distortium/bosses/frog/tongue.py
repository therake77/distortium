from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import RingEffect
from distortium.render.renderer import Color, Renderer
from distortium.world.backdrops import FLOOR_3
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material

if TYPE_CHECKING:
    from distortium.world.base import World


class FrogTongue(Entity):
    '''Ataque de lengua con aviso dorado; si se rebate con ``Parry``, queda clavada como plataforma.'''

    DRAW_LAYER : int = 25
    GOLD_COLOR : Color = (242, 206, 116, 235)
    PIN_TINT : Color = (255, 236, 180)
    _FALLBACK_SPRITE : ClassVar[Surface | None] = None

    origin : Vector2
    direction : Vector2
    max_length : float
    windup : float
    length : float
    elapsed : float
    pinned : bool
    pin_timer : float
    parryable : bool
    platform_layer : TileLayer | None
    sprite : Surface
    strike : Strike
    world : World | None
    on_pinned : Callable[[], None] | None
    _telegraphed : bool
    _retreated : bool

    def __init__(
            self,
            origin : Vector2,
            direction : Vector2,
            max_length : float = T.TONGUE_LENGTH,
            windup : float = T.TONGUE_WINDUP,
            sprite : Surface | None = None,
            on_pinned : Callable[[], None] | None = None,
        ) -> None:
        super().__init__(Vector2(origin), team=Team.ENEMY)
        self.origin = Vector2(origin)
        norm = direction.length()
        self.direction = Vector2(direction) / norm if norm > 1e-6 else Vector2(-1.0, 0.0)
        self.max_length = max(40.0, max_length)
        self.windup = max(0.0, windup)
        self.length = 0.0
        self.elapsed = 0.0
        self.pinned = False
        self.pin_timer = 0.0
        self.parryable = True
        self.platform_layer = None
        self.sprite = sprite if sprite is not None else self._default_sprite()
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.world = None
        self.on_pinned = on_pinned
        self._telegraphed = False
        self._retreated = False

    @property
    def tip(self) -> Vector2:
        return self.origin + self.direction * self.length

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        if self.pinned:
            self.pin_timer -= dt
            if self.pin_timer <= 0.0:
                self._detach_platform(world)
                self.kill()
            return

        self.elapsed += dt
        if not self._telegraphed:
            self._telegraphed = True
            world.add(RingEffect(world.vfx, self.origin, 6, 44, max(0.2, self.windup), self.GOLD_COLOR, width=3, frames=8))

        if self.elapsed < self.windup:
            return

        strike_t = self.elapsed - self.windup
        if strike_t < T.TONGUE_STRIKE_TIME:
            k = strike_t / max(1e-6, T.TONGUE_STRIKE_TIME)
            self.length = self.max_length * min(1.0, k)
            self.strike.sweep(self._active_area(), world)
            return

        retract_t = strike_t - T.TONGUE_STRIKE_TIME
        if retract_t < T.TONGUE_RETRACT_TIME:
            k = 1.0 - retract_t / max(1e-6, T.TONGUE_RETRACT_TIME)
            self.length = self.max_length * max(0.0, k)
            return

        self.length = 0.0
        self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.length <= 4.0:
            return
        angle = -math.degrees(math.atan2(self.direction.y, self.direction.x))
        base_w = self.sprite.get_width()
        steps = max(1, math.ceil(self.length / base_w))
        step_len = self.length / steps
        tint = self.PIN_TINT if self.pinned else None
        for i in range(steps):
            center = self.origin + self.direction * ((i + 0.5) * step_len) - camera_offset
            pos = Vector2(round(center.x - base_w / 2), round(center.y - self.sprite.get_height() / 2))
            renderer.draw(self.sprite, pos, angle=angle, tint=tint)

    def _active_area(self) -> Rect:
        p0 = self.origin
        p1 = self.tip
        pad = round(T.TONGUE_THICKNESS / 2)
        left = round(min(p0.x, p1.x)) - pad
        top = round(min(p0.y, p1.y)) - pad
        right = round(max(p0.x, p1.x)) + pad
        bottom = round(max(p0.y, p1.y)) + pad
        return Rect(left, top, max(12, right - left), max(12, bottom - top))

    def _build_attack(self) -> Attack:
        return Attack(
            origin=Vector2(self.origin),
            parryable=True,
            source=self,
            damage=T.TONGUE_DAMAGE,
            knockback=Vector2(T.TONGUE_KNOCKBACK),
            knockback_time=0.2,
            on_parried=self._on_parried,
        )

    def _on_parried(self, defender : Entity) -> None:
        if self.pinned:
            return
        self.pinned = True
        self.pin_timer = T.TONGUE_PIN_TIME
        self.length = max(self.length, self.max_length * 0.75)
        if self.world is not None:
            self._attach_platform(self.world)
            self.world.add(RingEffect(self.world.vfx, self.tip, 8, 56, 0.35, self.GOLD_COLOR, width=3, frames=8))
        if self.on_pinned is not None:
            self.on_pinned()

    def _attach_platform(self, world : World) -> None:
        self._detach_platform(world)
        self.platform_layer = self._build_platform_layer()
        world.ground.layers.append(self.platform_layer)

    def _detach_platform(self, world : World) -> None:
        if self.platform_layer is not None:
            self.platform_layer.collidable = False
            if self.platform_layer in world.ground.layers:
                world.ground.layers.remove(self.platform_layer)

    def _build_platform_layer(self) -> TileLayer:
        ts = T.TONGUE_PLATFORM_TILE
        p0 = self.origin
        p1 = self.tip
        left = math.floor(min(p0.x, p1.x) / ts) * ts - ts
        top = math.floor(min(p0.y, p1.y) / ts) * ts - ts
        right = math.ceil(max(p0.x, p1.x) / ts) * ts + ts
        bottom = math.ceil(max(p0.y, p1.y) / ts) * ts + ts
        cols = max(2, (right - left) // ts)
        rows = max(2, (bottom - top) // ts)
        grid = [["."] * cols for _ in range(rows)]
        samples = max(4, math.ceil(self.length / (ts * 0.5)))
        for idx in range(samples + 1):
            t = idx / samples
            pt = p0 + (p1 - p0) * t
            col = max(0, min(cols - 1, int((pt.x - left) // ts)))
            row = max(0, min(rows - 1, int((pt.y - top) // ts)))
            grid[row][col] = "="
        one_way = Material.invisible(one_way=True)
        return TileLayer(["".join(row) for row in grid], {"=": one_way}, ts, origin=Vector2(left, top), collidable=True)

    @classmethod
    def _default_sprite(cls) -> Surface:
        if cls._FALLBACK_SPRITE is None:
            w, h = 96, int(T.TONGUE_THICKNESS)
            surf = Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(surf, (*FLOOR_3.l3, 255), Rect(0, 3, w - 6, h - 6), border_radius=6)
            pygame.draw.rect(surf, (*FLOOR_3.accent, 210), Rect(4, 5, w - 14, 4), border_radius=2)
            pygame.draw.circle(surf, (*FLOOR_3.l4, 255), (w - 8, h // 2), h // 2 - 2)
            cls._FALLBACK_SPRITE = surf
        return cls._FALLBACK_SPRITE
