from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import MistEffect, RingEffect
from distortium.physics.body import Body
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class TelegraphGlint(Entity):
    '''Destello visual de anticipación (dorado para parriable, rojo para lluvia de gemas).'''

    DRAW_LAYER : int = 42
    ALPHA_STEP : int = 15
    GLINT_SIZE : tuple[int, int] = (54, 42)
    _CACHE : ClassVar[dict[tuple[int, int], Surface]] = {}

    color : Color
    lifetime : float
    time : float
    image : Surface

    def __init__(self, vfx : VfxLibrary, center : Vector2, color : Color, lifetime : float = 0.42) -> None:
        super().__init__(Vector2(center))
        self.color = color
        self.lifetime = lifetime
        self.time = 0.0
        self.image = self._glint_surface(vfx)

    @classmethod
    def _glint_surface(cls, vfx : VfxLibrary) -> Surface:
        key = cls.GLINT_SIZE
        if key not in cls._CACHE:
            raw = vfx.assets.load_image(f"{ChestRig.ASSET_PREFIX}17_destello_senuelo.png")
            cls._CACHE[key] = pygame.transform.smoothscale(raw, key)
        return cls._CACHE[key]

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = min(self.time / max(1e-6, self.lifetime), 1.0)
        alpha = round(255 * (1.0 - k * k) / self.ALPHA_STEP) * self.ALPHA_STEP
        if alpha <= 0:
            return
        corner = self.position - camera_offset - Vector2(self.image.get_size()) / 2
        renderer.draw(
            self.image,
            Vector2(round(corner.x), round(corner.y)),
            angle=round((k * 36.0) / 2.0) * 2.0,
            alpha=alpha,
            tint=self.color,
        )


class GemDecoy(Entity):
    '''Gema señuelo que cae sobre una marca roja del suelo: golpearla suena opaco y daña al jugador al tocarlo.'''

    DRAW_LAYER : int = 28
    GEM_ASSETS : tuple[str, ...] = (
        "14_gema_rubi.png",
        "15_gema_esmeralda.png",
        "16_gema_zafiro.png",
    )
    GLINT_ASSET : str = "17_destello_senuelo.png"
    _SPRITE_CACHE : ClassVar[dict[tuple[str, int, int], Surface]] = {}

    target : Entity
    floor_y : float
    mark : FloorMark
    strike : Strike
    image : Surface
    glint : Surface
    time : float
    _mark_added : bool

    def __init__(
            self,
            vfx : VfxLibrary,
            target_x : float,
            floor_y : float,
            target : Entity,
            variant : int = 0,
            delay : float = 0.0,
        ) -> None:
        size = Vector2(T.GEM_SIZE)
        start_y = floor_y - T.GEM_SPAWN_HEIGHT - delay * T.GEM_FALL_SPEED
        super().__init__(
            Vector2(target_x - size.x / 2, start_y),
            body=Body(size=size, velocity=Vector2(0.0, T.GEM_FALL_SPEED), gravity_scale=0.0),
            team=Team.ENEMY,
        )
        self.target = target
        self.floor_y = floor_y
        self.mark = FloorMark(vfx, target_x, floor_y)
        self.mark.COLOR = T.TELEGRAPH_RED[:3]
        self.mark.agitation = 1.0
        self.strike = Strike(Team.ENEMY, self._build_attack)
        gem_name = self.GEM_ASSETS[variant % len(self.GEM_ASSETS)]
        self.image = self._scaled_asset(vfx, gem_name, (round(size.x * 1.3), round(size.y * 1.25)))
        self.glint = self._scaled_asset(vfx, self.GLINT_ASSET, (round(size.x * 1.4), round(size.y * 1.1)))
        self.time = 0.0
        self._mark_added = False

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.alive else None

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        SoundBank.shared().play(SoundCue.DULL_HIT)
        return HitResult.IGNORED

    def attach_mark(self, world : World) -> None:
        if not self._mark_added:
            self._mark_added = True
            world.add(self.mark)

    @override
    def update(self, dt : float, world : World) -> None:
        self.attach_mark(world)
        self.time += dt
        self.position.y += T.GEM_FALL_SPEED * dt
        if self.target.alive and self.rect.colliderect(self.target.rect):
            self.strike.hit(self.target)
            self._shatter(world)
            return
        if self.position.y + self.rect.height >= self.floor_y:
            self.position.y = self.floor_y - self.rect.height
            self._shatter(world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        center = self.center - camera_offset
        gem_corner = center - Vector2(self.image.get_size()) / 2
        renderer.draw(self.image, Vector2(round(gem_corner.x), round(gem_corner.y)))
        glint_corner = center - Vector2(self.glint.get_size()) / 2
        alpha = 180 if int(self.time / 0.12) % 2 == 0 else 105
        renderer.draw(
            self.glint,
            Vector2(round(glint_corner.x), round(glint_corner.y)),
            alpha=alpha,
            tint=T.TELEGRAPH_RED,
        )

    @classmethod
    def _scaled_asset(cls, vfx : VfxLibrary, filename : str, size : tuple[int, int]) -> Surface:
        key = (filename, size[0], size[1])
        if key not in cls._SPRITE_CACHE:
            raw = vfx.assets.load_image(f"{ChestRig.ASSET_PREFIX}{filename}")
            cls._SPRITE_CACHE[key] = pygame.transform.smoothscale(raw, size)
        return cls._SPRITE_CACHE[key]

    def _build_attack(self) -> Attack:
        return Attack(
            origin=self.center,
            parryable=False,
            source=self,
            damage=T.GEM_DAMAGE,
            knockback=Vector2(T.GEM_KNOCKBACK),
        )

    def _shatter(self, world : World) -> None:
        point = Vector2(self.center.x, min(self.floor_y - 4.0, self.center.y))
        world.add(RingEffect(world.vfx, point, 6, 30, 0.24, T.TELEGRAPH_RED, width=2, frames=6))
        world.add(MistEffect(world.vfx, point, 6, 22, 0.28, T.TELEGRAPH_RED, velocity=Vector2(0.0, -25.0), frames=5))
        self.mark.kill()
        self.kill()
