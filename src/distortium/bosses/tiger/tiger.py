from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import ArenaBounds, RiggedCreature
from distortium.bosses.tiger.tiger_clips import TigerClips
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_states import (
    Dissolve,
    Lying,
    LyingSwipe,
    Retreat,
    Rise,
    Stalk,
    Stunned,
    TigerState,
)
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.health import Health
from distortium.entities.state_machine import StateMachine
from distortium.physics.body import Body
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.world.base import World


class Tiger(RiggedCreature):
    '''El tigre que no es real (jefe 1, fase 1): enorme, pálido, se deshace un poco con cada golpe.'''

    DRAW_LAYER : int = 10
    FORWARD : float = 16.0
    ALPHA_STEP : int = 15

    target : Entity
    arena : ArenaBounds
    rng : random.Random
    machine : StateMachine[Tiger]
    strike : Strike
    listeners : list[Callable[[TigerEvent], None]]
    _attack_spec : tuple[int, tuple[float, float]]

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            target : Entity,
            arena : ArenaBounds,
            rng : random.Random | None = None
        ) -> None:
        body = Body(size=Vector2(T.BODY_SIZE), max_fall=1400.0)
        super().__init__(
            position, skeleton, TigerClips.all(), TigerClips.IDLE, body,
            health=Health(T.MAX_HEALTH), forward=self.FORWARD, facing=-1
        )
        self.target = target
        self.arena = arena
        self.rng = rng if rng is not None else random.Random()
        self.listeners = []
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self._attack_spec = (0, (0.0, 0.0))
        self.machine = StateMachine(self, Stalk())

    def retreat(self) -> None:
        '''Llegó a la mitad de su vida: salta al centro, cae derrotado y ruge.'''
        self._lock()
        self.machine.change(Retreat())

    def rise(self) -> None:
        '''Regenerado por completo: se levanta y vuelve a pelear.'''
        self.machine.change(Rise())

    def dissolve(self) -> None:
        '''Cayó la última voz: se deshace en niebla (nunca existió).'''
        self._lock()
        self.machine.change(Dissolve())

    def stun(self, duration : float) -> None:
        self.machine.change(Stunned(duration))

    @property
    def is_down(self) -> bool:
        '''Tendido (fase 2): no ataca salvo el zarpazo al ras del suelo.'''
        return self.machine.is_in(Lying) or self.machine.is_in(LyingSwipe)

    def target_dx(self) -> float:
        '''Distancia horizontal con signo del centro del tigre al del objetivo.'''
        return self.target.center.x - self.center.x

    def front_area(self, width : float, height : float, overlap : float) -> Rect:
        '''Rectángulo delante del tigre, apoyado en el suelo, que se mete ``overlap`` px en su cuerpo.'''
        box = self.rect
        if self.facing > 0:
            x = box.right - overlap
        else:
            x = box.left + overlap - width
        return Rect(round(x), round(box.bottom - height), round(width), round(height))

    @property
    def mouth(self) -> Vector2:
        '''Más o menos dónde está la boca (para la onda del rugido).'''
        box = self.rect
        return Vector2(box.centerx + self.facing * box.width * 0.55, box.bottom - box.height * 0.55)

    @property
    def eye_anchor(self) -> Vector2:
        '''Posición mundial del ojo rojo en la pose actual.'''
        pose = self.skeleton_visual.animator.pose
        local = self.skeleton_visual.skeleton.punto(pose, TigerRig.HEAD, TigerRig.EYE_LOCAL)
        box = self.rect
        return Vector2(box.centerx + self.facing * (self.FORWARD + local.x), box.bottom + local.y)

    def eye_glint(self) -> tuple[Color, float] | None:
        state = self.machine.state
        if isinstance(state, TigerState):
            return state.eye_glint(self.machine.time)
        return None

    @property
    @override
    def hurtbox(self) -> Rect | None:
        if self.health is None or not self.alive:
            return None
        if self.is_down:
            box = self.rect
            return Rect(box.left, box.bottom - T.LYING_HURTBOX_HEIGHT, box.width, T.LYING_HURTBOX_HEIGHT)
        return self.rect

    def begin_attack(self, damage : int, knockback : tuple[float, float]) -> None:
        '''Un golpe nuevo: cada objetivo puede recibirlo una sola vez.'''
        self._attack_spec = (damage, knockback)
        self.strike.reset()

    def hit_area(self, area : Rect, world : World) -> None:
        self.strike.sweep(area, world)

    def subscribe(self, listener : Callable[[TigerEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : TigerEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.machine.update(dt)
        super().update(dt, world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        super().draw(renderer, camera_offset)
        if not self.alive or self.world is None:
            return
        glint = self.eye_glint()
        if glint is None:
            return
        color, progress = glint
        pulse = math.sin(min(1.0, max(0.0, progress)) * math.pi)
        alpha = round(255 * (0.45 + 0.55 * pulse) / self.ALPHA_STEP) * self.ALPHA_STEP
        center = self.eye_anchor - camera_offset
        vfx = self.world.vfx
        halo = vfx.blob(T.GLINT_HALO_RADIUS, squash=1.0)
        renderer.draw(
            halo,
            Vector2(round(center.x - halo.get_width() / 2), round(center.y - halo.get_height() / 2)),
            alpha=alpha,
            blend=BlendMode.ADD,
            tint=color,
        )
        ray = vfx.blob(T.GLINT_RAY_RADIUS, squash=0.4)
        ray_pos = Vector2(round(center.x - ray.get_width() / 2), round(center.y - ray.get_height() / 2))
        for angle in (0.0, 90.0):
            renderer.draw(ray, ray_pos, angle=angle, alpha=alpha, blend=BlendMode.ADD, tint=color)
        core = vfx.blob(T.GLINT_CORE_RADIUS, squash=1.0)
        renderer.draw(
            core,
            Vector2(round(center.x - core.get_width() / 2), round(center.y - core.get_height() / 2)),
            alpha=alpha,
            blend=BlendMode.ADD,
            tint=(255, 255, 255),
        )

    def _build_attack(self) -> Attack:
        damage, knockback = self._attack_spec
        return Attack(
            origin=self.center,
            source=self,
            damage=damage,
            knockback=Vector2(knockback),
            knockback_time=0.22,
            on_parried=self._on_parried,
        )

    def _on_parried(self, defender : Entity) -> None:
        '''Rebatido: el golpe no entra y el tigre queda aturdido, retrocediendo un poco.'''
        if self.body is not None:
            self.body.velocity.x = -self.facing * 180.0
        self.stun(T.PARRY_STUN)

    def _lock(self) -> None:
        if self.health is not None:
            self.health.locked = True
