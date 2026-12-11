from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.base import Entity
from distortium.entities.effects import RingEffect
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.vfx.particles.particle_tuning import ParticleTuning

if TYPE_CHECKING:
    from distortium.entities.player import Player
    from distortium.world.base import World


class BossKey(Entity):
    '''Llave temática que aparece sobre el suelo de la arena tras derrotar a un jefe.'''

    DRAW_LAYER : int = 35
    SPRITE_DIR : str = "sprites/llave/"
    FALLBACK_KEY : str = "llave_tigre"
    HOVER_HEIGHT : float = 54.0
    BOB_AMPLITUDE : float = 7.0
    BOB_SPEED : float = 2.8
    SPAWN_TIME : float = 0.4
    SPAWN_MIN_SCALE : float = 0.25
    SCALE_STEP : float = 0.05
    HALO_SIZE : int = 136
    HALO_ALPHA_BASE : int = 120
    HALO_ALPHA_PULSE : int = 45
    ALPHA_STEP : int = 15
    MOTE_INTERVAL : float = 0.35
    PICKUP_SIZE : tuple[int, int] = (64, 72)
    PICKUP_ZOOM_PUNCH : float = 0.05

    key_id : str
    anchor : Vector2
    player : Player
    on_collect : Callable[[], None]
    sounds : SoundLibrary
    time : float
    _assets : AssetManager | None
    _sprite : Surface | None
    _halo : Surface | None
    _spawned : bool
    _collected : bool
    _mote_timer : float

    def __init__(
            self,
            key_id : str,
            anchor : Vector2,
            player : Player,
            on_collect : Callable[[], None],
            sounds : SoundLibrary | None = None,
            assets : AssetManager | None = None
        ) -> None:
        self.key_id = key_id
        self.anchor = Vector2(anchor)
        self.player = player
        self.on_collect = on_collect
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.time = 0.0
        self._assets = assets
        self._sprite = None
        self._halo = None
        self._spawned = False
        self._collected = False
        self._mote_timer = 0.0
        super().__init__(self._hover_center(0.0))

    @property
    def sprite(self) -> Surface:
        if self._sprite is None:
            self._sprite = self._load_sprite()
        return self._sprite

    @property
    def pickup_rect(self) -> Rect:
        width, height = self.PICKUP_SIZE
        center = self.position
        return Rect(round(center.x - width / 2), round(center.y - height / 2), width, height)

    @override
    def update(self, dt : float, world : World) -> None:
        if self._collected:
            return
        self._ensure_resources(world)
        if not self._spawned:
            self._spawned = True
            self._emit_spawn(world)
        self.time += dt
        self.position = self._hover_center(self.time)
        self._mote_timer += dt
        if self._mote_timer >= self.MOTE_INTERVAL:
            self._mote_timer -= self.MOTE_INTERVAL
            world.particles.burst(ParticleTuning.KEY_MOTE, self.position)
        if self.pickup_rect.colliderect(self.player.rect):
            self._collect(world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self._collected:
            return
        center = self.position - camera_offset
        scale = self._spawn_scale()
        if self._halo is not None:
            pulse = self.HALO_ALPHA_BASE + self.HALO_ALPHA_PULSE * (0.5 + 0.5 * math.sin(self.time * self.BOB_SPEED))
            halo_alpha = round(pulse * scale / self.ALPHA_STEP) * self.ALPHA_STEP
            if halo_alpha > 0:
                halo_pos = center - Vector2(self._halo.get_size()) / 2
                renderer.draw(self._halo, Vector2(round(halo_pos.x), round(halo_pos.y)),
                              alpha=halo_alpha, blend=BlendMode.ADD, tint=ParticleTuning.GOLD)
        sprite = self.sprite
        sprite_pos = center - Vector2(sprite.get_size()) / 2
        renderer.draw(sprite, Vector2(round(sprite_pos.x), round(sprite_pos.y)), scale=scale)

    def _hover_center(self, elapsed : float) -> Vector2:
        bob = math.sin(elapsed * self.BOB_SPEED) * self.BOB_AMPLITUDE
        return Vector2(self.anchor.x, self.anchor.y - self.HOVER_HEIGHT + bob)

    def _spawn_scale(self) -> float:
        progress = min(1.0, self.time / self.SPAWN_TIME)
        raw = self.SPAWN_MIN_SCALE + (1.0 - self.SPAWN_MIN_SCALE) * (1.0 - (1.0 - progress) ** 2)
        return round(raw / self.SCALE_STEP) * self.SCALE_STEP

    def _ensure_resources(self, world : World) -> None:
        if self._assets is None:
            candidate = getattr(world.vfx, "assets", None)
            if isinstance(candidate, AssetManager):
                self._assets = candidate
        if self._halo is None:
            particle = getattr(world.vfx, "particle", None)
            if callable(particle):
                result = particle("luz", self.HALO_SIZE)
                if isinstance(result, Surface):
                    self._halo = result

    def _load_sprite(self) -> Surface:
        if self._assets is not None:
            for name in (self.key_id, self.FALLBACK_KEY):
                try:
                    return self._assets.load_image(f"{self.SPRITE_DIR}{name}.png")
                except (FileNotFoundError, pygame.error):
                    continue
        surface = Surface((48, 48), pygame.SRCALPHA)
        surface.fill(ParticleTuning.GOLD)
        return surface

    def _emit_spawn(self, world : World) -> None:
        world.add(RingEffect(world.vfx, self.position, 8, 52, 0.45, ParticleTuning.GOLD, width=3, frames=8))
        world.particles.burst(ParticleTuning.KEY_SPAWN, self.position)
        self.sounds.play(SoundCue.GOLDEN_CHIME)

    def _collect(self, world : World) -> None:
        self._collected = True
        self.sounds.play(SoundCue.HARMONY_READY)
        world.add(RingEffect(world.vfx, self.position, 10, 74, 0.4, ParticleTuning.FLASH, width=3, frames=8))
        world.particles.burst(ParticleTuning.KEY_PICKUP, self.position)
        world.zoom_punch(self.PICKUP_ZOOM_PUNCH)
        self.kill()
        self.on_collect()
