from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import MistEffect
from distortium.entities.health import Health, HealthEvent
from distortium.physics.body import Body
from distortium.render.renderer import Renderer
from distortium.world.backdrops import FLOOR_3

if TYPE_CHECKING:
    from distortium.world.base import World


class Tadpole(Entity):
    '''Renacuajo invocado por la rana: sprite procedural cacheado con la paleta ``FLOOR_3``.'''

    DRAW_LAYER : int = 12
    _FRAMES_CACHE : ClassVar[list[Surface] | None] = None

    target : Entity
    strike : Strike
    hop_timer : float
    anim_time : float
    world : World | None

    def __init__(self, position : Vector2, target : Entity, facing : int = -1) -> None:
        body = Body(size=Vector2(T.TADPOLE_SIZE), max_fall=1000.0)
        super().__init__(
            position,
            body=body,
            health=Health(T.TADPOLE_HEALTH),
            facing=facing,
            team=Team.ENEMY,
        )
        self.target = target
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.hop_timer = 0.2
        self.anim_time = 0.0
        self.world = None
        assert self.health is not None
        self.health.subscribe(self._on_health)

    @classmethod
    def cached_frames(cls) -> list[Surface]:
        if cls._FRAMES_CACHE is None:
            cls._FRAMES_CACHE = [cls._build_frame(0), cls._build_frame(1)]
        return cls._FRAMES_CACHE

    @staticmethod
    def _build_frame(phase : int) -> Surface:
        w, h = 40, 24
        surf = Surface((w, h), pygame.SRCALPHA)
        head_cx, head_cy = 28, h // 2
        tail_offset = -3 if phase == 0 else 3
        tail_pts = [
            (22, head_cy - 4),
            (10, head_cy + tail_offset - 3),
            (2, head_cy + tail_offset),
            (10, head_cy + tail_offset + 3),
            (22, head_cy + 4),
        ]
        pygame.draw.polygon(surf, (*FLOOR_3.l2, 255), tail_pts)
        pygame.draw.ellipse(surf, (*FLOOR_3.l1, 255), (head_cx - 10, head_cy - 8, 20, 16))
        pygame.draw.ellipse(surf, (*FLOOR_3.l3, 255), (head_cx - 8, head_cy - 6, 15, 11))
        pygame.draw.circle(surf, (*FLOOR_3.accent, 255), (head_cx + 4, head_cy - 2), 2)
        return surf

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.anim_time += dt
        assert self.body is not None
        dx = self.target.center.x - self.center.x
        if abs(dx) > 4.0:
            self.facing = 1 if dx > 0 else -1
        self.body.velocity.x = self.facing * T.TADPOLE_SPEED
        self.hop_timer -= dt
        if self.body.contacts.down and self.hop_timer <= 0.0:
            self.hop_timer = T.TADPOLE_HOP_INTERVAL
            self.body.velocity.y = -T.TADPOLE_HOP_SPEED
        super().update(dt, world)
        if self.alive:
            self.strike.reset()
            self.strike.sweep(self.rect, world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        frames = self.cached_frames()
        frame = frames[int(self.anim_time * 8.0) % len(frames)]
        box = self.rect
        pos = Vector2(
            round(box.centerx - frame.get_width() / 2 - camera_offset.x),
            round(box.bottom - frame.get_height() - camera_offset.y),
        )
        renderer.draw(frame, pos, flip_x=self.facing < 0)

    def _build_attack(self) -> Attack:
        return Attack(
            origin=self.center,
            parryable=True,
            source=self,
            damage=T.TADPOLE_DAMAGE,
            knockback=Vector2(T.TADPOLE_KNOCKBACK),
            knockback_time=0.16,
            on_parried=self._on_parried,
        )

    def _on_parried(self, defender : Entity) -> None:
        if self.health is not None and self.health.alive:
            self.health.damage(self.health.current)

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DIED:
            if self.world is not None:
                self.world.add(
                    MistEffect(
                        self.world.vfx,
                        self.center,
                        6,
                        22,
                        0.4,
                        (*FLOOR_3.fog, 200),
                        velocity=Vector2(0, -25),
                    )
                )
            self.kill()
