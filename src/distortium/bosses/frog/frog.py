from __future__ import annotations

import random
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.frog.frog_clips import FrogClips
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_states import (
    CoverSky,
    Croak,
    Dissolve,
    IdleWait,
    OnBack,
)
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.rigged_creature import ArenaBounds, RiggedCreature
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.health import Health, HealthEvent
from distortium.entities.state_machine import StateMachine
from distortium.physics.body import Body

if TYPE_CHECKING:
    from distortium.world.base import World


class Frog(RiggedCreature):
    '''La Rana en el Pozo (jefe 3, 井底之蛙): lengua rebatible, salto aplastante, croar y renacuajos.'''

    DRAW_LAYER : int = 10

    target : Entity
    arena : ArenaBounds
    rng : random.Random
    tongue_sprite : Surface | None
    machine : StateMachine[Frog]
    strike : Strike
    listeners : list[Callable[[FrogEvent], None]]
    cover_cooldown : float
    dying : bool
    _attack_spec : tuple[int, tuple[float, float]]

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            target : Entity,
            arena : ArenaBounds,
            rng : random.Random | None = None,
            tongue_sprite : Surface | None = None,
        ) -> None:
        body = Body(size=Vector2(T.BODY_SIZE), max_fall=1400.0)
        super().__init__(
            position,
            skeleton,
            FrogClips.all(),
            FrogClips.IDLE,
            body,
            health=Health(T.MAX_HEALTH),
            facing=-1,
        )
        self.target = target
        self.arena = arena
        self.rng = rng if rng is not None else random.Random()
        self.tongue_sprite = tongue_sprite
        self.listeners = []
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.cover_cooldown = 0.0
        self.dying = False
        self._attack_spec = (0, (0.0, 0.0))
        self.machine = StateMachine(self, IdleWait(0.5))

    @property
    def phase_two(self) -> bool:
        return self.health is not None and self.health.fraction <= T.PHASE_TWO_AT

    @property
    def on_back(self) -> bool:
        return self.machine.is_in(OnBack)

    @property
    @override
    def hurtbox(self) -> Rect | None:
        if self.health is None or not self.alive or self.dying:
            return None
        if self.on_back:
            box = self.rect
            return Rect(box.left, box.bottom - T.ON_BACK_HURTBOX_HEIGHT, box.width, T.ON_BACK_HURTBOX_HEIGHT)
        return self.rect

    def stun(self, duration : float) -> None:
        if not self.dying:
            self.machine.change(OnBack(duration))

    def target_dx(self) -> float:
        return self.target.center.x - self.center.x

    def mouth_world(self) -> Vector2:
        local = self.skeleton_visual.skeleton.punto(
            self.skeleton_visual.animator.pose,
            FrogRig.MOUTH_BONE,
            FrogRig.MOUTH_LOCAL,
        )
        shift = Vector2(-self.skeleton_visual.forward if self.facing < 0 else self.skeleton_visual.forward, 0.0)
        ground = self.position + self.skeleton_visual.ground + shift
        sign = -1.0 if self.facing < 0 else 1.0
        return Vector2(ground.x + sign * local.x, ground.y + local.y)

    def trigger_croak(self) -> None:
        self.machine.change(Croak())

    def spawn_tadpoles(self, world : World | None = None) -> list[Tadpole]:
        target_world = world if world is not None else self.world
        if target_world is None:
            return []
        spawned : list[Tadpole] = []
        base_x = self.center.x
        y = self.arena.floor_y - T.TADPOLE_SIZE[1]
        for idx in range(T.TADPOLE_GROUP_SIZE):
            offset = (idx - 1) * 44.0
            x = self.arena.clamp_x(base_x + offset, T.TADPOLE_SIZE[0] / 2 + 8.0) - T.TADPOLE_SIZE[0] / 2
            tadpole = Tadpole(Vector2(x, y), self.target, facing=self.facing)
            tadpole.hop_timer = 0.12 * idx
            target_world.add(tadpole)
            spawned.append(tadpole)
        return spawned

    def begin_attack(self, damage : int, knockback : tuple[float, float]) -> None:
        self._attack_spec = (damage, knockback)
        self.strike.reset()

    def hit_area(self, area : Rect, world : World) -> None:
        self.strike.sweep(area, world)

    def subscribe(self, listener : Callable[[FrogEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : FrogEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        if self.cover_cooldown > 0.0:
            self.cover_cooldown = max(0.0, self.cover_cooldown - dt)
        self.machine.update(dt)
        super().update(dt, world)

    def _build_attack(self) -> Attack:
        damage, knockback = self._attack_spec
        return Attack(
            origin=self.center,
            parryable=False,
            source=self,
            damage=damage,
            knockback=Vector2(knockback),
            knockback_time=0.22,
        )

    @override
    def _on_health(self, event : HealthEvent, amount : float) -> None:
        super()._on_health(event, amount)
        if event == HealthEvent.DAMAGED:
            if self.machine.is_in(CoverSky) and (self.body is None or not self.body.contacts.down):
                self.emit(FrogEvent.CRASHED_ON_BACK)
                self.machine.change(OnBack())
            if self.health is None or self.health.alive:
                self.emit(FrogEvent.HIT_LANDED)
        elif event == HealthEvent.DIED and not self.dying:
            self.dying = True
            if self.health is not None:
                self.health.locked = True
            self.machine.change(Dissolve())
            self.emit(FrogEvent.HIT_LANDED)
