from __future__ import annotations

import math
from typing import TYPE_CHECKING, ClassVar, override
from weakref import WeakKeyDictionary

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import RiggedCreature
from distortium.bosses.tiger.pillar import Pillar
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.bosses.tiger.whisperer_clips import WhispererClips as C
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import RingEffect
from distortium.entities.health import Health, HealthEvent
from distortium.physics.body import Body
from distortium.render.renderer import Color, Renderer
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class Whisperer(RiggedCreature):
    '''Una de las tres figuras que susurran (fase 2): agachada en la cima de su pilar, sin rostro, solo boca.'''

    DRAW_LAYER : int = 25
    FADE_TIME : float = 0.9

    pillar : Pillar
    target : Entity
    wave_timer : Timer
    hurt_timer : Timer
    dying : bool
    vanishing : bool
    _fade : float

    def __init__(
            self,
            skeleton : Skeleton,
            pillar : Pillar,
            target : Entity,
            facing : int,
            first_wave_delay : float
        ) -> None:
        body = Body(size=Vector2(T.FIGURE_BODY), gravity_scale=0.0)
        super().__init__(Vector2(0, 0), skeleton, C.all(), C.WHISPER, body,
                         health=Health(T.FIGURE_HEALTH, invulnerability=0.25), facing=facing)
        self.pillar = pillar
        self.target = target
        self.wave_timer = Timer(T.WAVE_INTERVAL)
        self.wave_timer.start(first_wave_delay)
        self.hurt_timer = Timer(C.HURT_TIME)
        self.dying = False
        self.vanishing = False
        self._fade = 0.0
        assert self.health is not None
        self.health.subscribe(self._on_damage)
        self._follow_pillar()

    @property
    def voice(self) -> bool:
        '''¿Sigue susurrando? (viva, sin desvanecerse y con su pilar arriba).'''
        return self.alive and not self.dying and not self.vanishing and self.pillar.is_up

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.voice else None

    def vanish(self) -> None:
        '''El tigre se regeneró: la figura se desvanece (sin morir) mientras su pilar baja.'''
        self.vanishing = True

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self._follow_pillar()
        if self.dying or self.vanishing:
            self._fade += dt
            self.opacity = max(0.0, 1.0 - self._fade / (C.DIE_TIME if self.dying else self.FADE_TIME))
            if self.opacity <= 0.0:
                self.kill()
        else:
            self._whisper(dt, world)
        self.flicker.update(dt)
        if self.health is not None:
            self.health.update(dt)
        self.skeleton_visual.update(dt, self)
        self.skeleton_visual.alpha = self._alpha()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.pillar.top_y > self.pillar.floor_y - self.rect.height * 0.25:
            return
        super().draw(renderer, camera_offset)

    def _follow_pillar(self) -> None:
        assert self.body is not None
        self.position = Vector2(self.pillar.center_x - self.body.size.x / 2, self.pillar.top_y - self.body.size.y)

    def _whisper(self, dt : float, world : World) -> None:
        self.hurt_timer.update(dt)
        if not self.hurt_timer.active and self.state != C.WHISPER:
            self.play(C.WHISPER)
        if not self.voice:
            return
        self.wave_timer.update(dt)
        if not self.wave_timer.active and (self.target.center - self.mouth).length() <= T.WAVE_RANGE:
            self.wave_timer.start()
            world.add(WhisperWave(world.vfx, self.mouth, self.target))

    @property
    def mouth(self) -> Vector2:
        box = self.rect
        return Vector2(box.centerx + self.facing * box.width * 0.45, box.top + box.height * 0.2)

    def _on_damage(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.play(C.HURT)
            self.hurt_timer.start()
            self.wave_timer.start()
        elif event == HealthEvent.DIED:
            self.dying = True
            self.play(C.DIE)


class WhisperWave(Entity):
    '''Un susurro: onda visible que viaja hacia donde estaba el jugador al soltarla.'''

    DRAW_LAYER : int = 40
    IMAGE : str = "sprites/new/Distortium_Jefe1b_Susurrante/partes/15_onda_susurro.png"
    COLOR : Color = (240, 190, 190, 250)
    cancelable_by_wave : bool = True
    PULSE : float = 0.35
    _SPRITE_CACHE : ClassVar[WeakKeyDictionary[Surface, dict[int, Surface]]] = WeakKeyDictionary()

    velocity : Vector2
    target : Entity
    strike : Strike
    time : float
    sprite : Surface
    angle : float

    def __init__(self, vfx : VfxLibrary, origin : Vector2, target : Entity) -> None:
        super().__init__(Vector2(origin), team=Team.ENEMY)
        direction = target.center - origin
        if direction.length_squared() == 0:
            direction = Vector2(1, 0)
        self.velocity = direction.normalize() * T.WAVE_SPEED
        self.target = target
        self.strike = Strike(Team.ENEMY, self._attack)
        self.time = 0.0
        self.sprite = self._scaled_sprite(vfx.assets.load_image(self.IMAGE), T.WAVE_RADIUS)
        self.angle = round(-math.degrees(math.atan2(self.velocity.y, self.velocity.x)) / 2) * 2

    @classmethod
    def _scaled_sprite(cls, raw : Surface, radius : float) -> Surface:
        height = max(1, round(radius * 2))
        by_height = cls._SPRITE_CACHE.get(raw)
        if by_height is None:
            by_height = {}
            cls._SPRITE_CACHE[raw] = by_height
        cached = by_height.get(height)
        if cached is None:
            width = max(1, round(raw.get_width() * height / max(1, raw.get_height())))
            cached = pygame.transform.smoothscale(raw, (width, height))
            by_height[height] = cached
        return cached

    @property
    def area(self) -> Rect:
        r = round(T.WAVE_HIT_RADIUS)
        return Rect(round(self.position.x - r), round(self.position.y - r), 2 * r, 2 * r)

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        self.position += self.velocity * dt
        if self.time >= T.WAVE_LIFETIME:
            self.kill()
            return
        if (
            self.target.alive
            and self.area.colliderect(self.target.rect)
            and self.strike.hit(self.target) is not HitResult.IGNORED
        ):
            self._burst(world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        pulse = 0.8 + 0.2 * math.sin(self.time * 2 * math.pi / self.PULSE)
        fade = min(1.0, (T.WAVE_LIFETIME - self.time) / 0.6)
        alpha = round(255 * fade * pulse / 15) * 15
        corner = self.position - camera_offset - Vector2(self.sprite.get_size()) / 2
        renderer.draw(self.sprite, Vector2(round(corner.x), round(corner.y)), angle=self.angle, alpha=alpha)

    def _attack(self) -> Attack:
        return Attack(
            origin=Vector2(self.position) - self.velocity.normalize() * 40,
            source=self,
            damage=T.WAVE_DAMAGE,
            knockback=Vector2(T.WAVE_PUSH),
            knockback_time=T.WAVE_PUSH_TIME,
        )

    def _burst(self, world : World) -> None:
        world.add(RingEffect(world.vfx, Vector2(self.position), 6, 30, 0.3, self.COLOR, width=2, frames=6))
        self.kill()
