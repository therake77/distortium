from __future__ import annotations

import math
from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import MistEffect, RingEffect
from distortium.physics.body import Body
from distortium.render.renderer import Renderer

if TYPE_CHECKING:
    from distortium.world.base import World


class CoinProjectile(Entity):
    '''Moneda dorada rebotadora: rebota contra suelo y muros; rebatirla suena "clonc" y nunca daña al cofre.'''

    DRAW_LAYER : int = 29
    _SURFACE_CACHE : ClassVar[dict[tuple[int, int], Surface]] = {}

    arena : ArenaBounds
    target : Entity
    strike : Strike
    surface : Surface
    time : float
    bounces : int
    deflected : bool
    _world : World | None

    def __init__(
            self,
            origin : Vector2,
            velocity : Vector2,
            arena : ArenaBounds,
            target : Entity,
        ) -> None:
        size = Vector2(T.COIN_SIZE)
        super().__init__(
            Vector2(origin) - size / 2,
            body=Body(size=size, velocity=Vector2(velocity), gravity_scale=T.COIN_GRAVITY_SCALE, max_fall=900.0),
            team=Team.ENEMY,
        )
        self.arena = arena
        self.target = target
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.surface = self.coin_surface(round(size.x), round(size.y))
        self.time = 0.0
        self.bounces = 0
        self.deflected = False
        self._world = None

    @classmethod
    def coin_surface(cls, width : int, height : int) -> Surface:
        key = (width, height)
        cached = cls._SURFACE_CACHE.get(key)
        if cached is not None:
            return cached
        surf = Surface(key, pygame.SRCALPHA)
        cx = (width - 1) / 2.0
        cy = (height - 1) / 2.0
        rx = max(1.0, width / 2.0)
        ry = max(1.0, height / 2.0)
        for py in range(height):
            for px in range(width):
                nx = (px - cx) / rx
                ny = (py - cy) / ry
                dist = math.hypot(nx, ny)
                if dist > 1.0:
                    continue
                if dist > 0.80:
                    color = (166, 126, 48, 255)
                elif math.hypot(nx + 0.25, ny + 0.25) < 0.35:
                    color = (255, 244, 196, 255)
                elif abs(nx) < 0.16 and abs(ny) < 0.45:
                    color = (212, 174, 72, 255)
                else:
                    color = (242, 206, 116, 255)
                surf.set_at((px, py), color)
        cls._SURFACE_CACHE[key] = surf
        return surf

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.alive else None

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        SoundBank.shared().play(SoundCue.DULL_HIT)
        return HitResult.IGNORED

    def deflects_wave(self, _wave : Entity, world : World) -> None:
        if self.deflected:
            return
        self.deflected = True
        self.team = Team.NEUTRAL
        if self.body is not None:
            self.body.velocity.x = -self.body.velocity.x
            self.body.velocity.y = -T.COIN_BOUNCE_Y * 0.65
        SoundBank.shared().play(SoundCue.DULL_HIT)
        world.add(RingEffect(world.vfx, self.center, 4, 22, 0.2, T.TELEGRAPH_GOLD, width=2, frames=5))

    @override
    def update(self, dt : float, world : World) -> None:
        self._world = world
        assert self.body is not None
        prev_vx = self.body.velocity.x
        prev_vy = self.body.velocity.y
        super().update(dt, world)
        self.time += dt
        self._handle_bounces(prev_vx, prev_vy)
        if not self.deflected and self.target.alive and self.rect.colliderect(self.target.rect):
            self.strike.hit(self.target)
        if self.time >= T.COIN_LIFETIME or self.bounces >= T.COIN_MAX_BOUNCES:
            world.add(MistEffect(world.vfx, self.center, 4, 16, 0.22, T.TELEGRAPH_GOLD, frames=4))
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        pos = self.position - camera_offset
        angle = round((self.time * 360.0) / 6.0) * 6.0
        renderer.draw(self.surface, Vector2(round(pos.x), round(pos.y)), angle=angle)

    def _handle_bounces(self, prev_vx : float, prev_vy : float) -> None:
        assert self.body is not None
        bounced = False
        if self.body.contacts.down:
            self.body.velocity.y = -max(T.COIN_BOUNCE_Y * 0.75, abs(prev_vy) * T.COIN_RESTITUTION)
            bounced = True
        elif self.body.contacts.up:
            self.body.velocity.y = abs(prev_vy) * T.COIN_RESTITUTION
            bounced = True
        if self.body.contacts.left or self.position.x <= self.arena.left:
            self.position.x = max(self.position.x, self.arena.left)
            self.body.velocity.x = max(120.0, abs(prev_vx) * T.COIN_RESTITUTION)
            bounced = True
        elif self.body.contacts.right or self.position.x + self.body.size.x >= self.arena.right:
            self.position.x = min(self.position.x, self.arena.right - self.body.size.x)
            self.body.velocity.x = -max(120.0, abs(prev_vx) * T.COIN_RESTITUTION)
            bounced = True
        if bounced:
            self.bounces += 1

    def _build_attack(self) -> Attack:
        return Attack(
            origin=self.center,
            parryable=True,
            source=self,
            damage=T.COIN_DAMAGE,
            knockback=Vector2(T.COIN_KNOCKBACK),
            on_parried=self._on_parried,
        )

    def _on_parried(self, defender : Entity) -> None:
        self.deflected = True
        self.team = Team.NEUTRAL
        SoundBank.shared().play(SoundCue.DULL_HIT)
        if self.body is not None:
            away = 1 if self.center.x >= defender.center.x else -1
            self.body.velocity = Vector2(away * T.COIN_DEFLECT_SPEED, -T.COIN_BOUNCE_Y * 0.65)
        if self._world is not None:
            self._world.add(RingEffect(self._world.vfx, self.center, 4, 24, 0.22, T.TELEGRAPH_GOLD, width=2, frames=5))
