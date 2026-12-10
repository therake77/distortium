from __future__ import annotations

import random
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.bosses.chest.chest_clips import ChestClips
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_states import (
    Bite,
    BiteWindup,
    ChestDissolve,
    ChestStunned,
    CoinVolley,
    GemRain,
    IdleClosed,
    LastBreath,
    OpenWindow,
    PhaseTwoTransform,
)
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy
from distortium.bosses.rigged_creature import ArenaBounds, RiggedCreature
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import MistEffect
from distortium.entities.health import Health, HealthEvent
from distortium.entities.sound_wave import SoundWave
from distortium.entities.state_machine import State, StateMachine
from distortium.entities.weapon import TuningFork, WeaponPhase
from distortium.physics.body import Body

if TYPE_CHECKING:
    from distortium.world.base import World


class Chest(RiggedCreature):
    '''Jefe 2 - El Cofre (买椟还珠): solo su perla opaca expuesta recibe daño real.'''

    DRAW_LAYER : int = 10

    target : Entity
    arena : ArenaBounds
    rng : random.Random
    machine : StateMachine[Chest]
    strike : Strike
    listeners : list[Callable[[ChestEvent], None]]
    in_phase_two : bool
    in_last_breath : bool
    _attack_spec : tuple[int, tuple[float, float]]
    _attack_index : int

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            target : Entity,
            arena : ArenaBounds,
            rng : random.Random | None = None,
        ) -> None:
        body = Body(size=Vector2(T.BODY_SIZE), max_fall=1400.0)
        super().__init__(
            position,
            skeleton,
            ChestClips.all(),
            ChestClips.IDLE,
            body,
            health=Health(T.MAX_HEALTH),
            facing=-1,
        )
        self.target = target
        self.arena = arena
        self.rng = rng if rng is not None else random.Random()
        self.listeners = []
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.in_phase_two = False
        self.in_last_breath = False
        self._attack_spec = (0, (0.0, 0.0))
        self._attack_index = 0
        self.skeleton_visual.set_part_hidden(ChestRig.CROWN_F2, True)
        self.machine = StateMachine(self, IdleClosed())

    @property
    def pearl_exposed(self) -> bool:
        return (
            self.machine.is_in(OpenWindow)
            or self.machine.is_in(ChestStunned)
            or self.machine.is_in(LastBreath)
        )

    @property
    def can_swap(self) -> bool:
        return (
            self.alive
            and self.in_phase_two
            and not self.in_last_breath
            and not self.machine.is_in(Bite)
            and not self.machine.is_in(ChestDissolve)
        )

    @property
    def mouth(self) -> Vector2:
        box = self.rect
        return Vector2(box.centerx + self.facing * box.width * 0.45, box.top + box.height * 0.28)

    def pearl_world_position(self) -> Vector2:
        pose = self.skeleton_visual.animator.pose
        model_pt = self.skeleton_visual.skeleton.punto(pose, ChestRig.PEARL_WEAKPOINT, ChestRig.PEARL_LOCAL)
        flip_x = self.facing < 0
        sign = -1 if flip_x else 1
        shift = Vector2(-self.skeleton_visual.forward if flip_x else self.skeleton_visual.forward, 0.0)
        ground_world = self.position + self.skeleton_visual.ground + shift
        return Vector2(ground_world.x + sign * model_pt.x, ground_world.y + model_pt.y)

    def pearl_rect(self) -> Rect:
        center = self.pearl_world_position()
        radius = round(T.PEARL_HIT_RADIUS)
        return Rect(round(center.x - radius), round(center.y - radius), radius * 2, radius * 2)

    def open_window(self, duration : float | None = None) -> None:
        self.machine.change(OpenWindow(duration))

    def start_bite(self) -> None:
        self.machine.change(BiteWindup())

    def start_gem_rain(self) -> None:
        self.machine.change(GemRain())

    def start_coin_volley(self) -> None:
        self.machine.change(CoinVolley())

    def stun(self, duration : float = T.PARRY_STUN) -> None:
        if not self.in_last_breath and not self.machine.is_in(ChestDissolve):
            self.machine.change(ChestStunned(duration))

    def choose_next_attack(self) -> State[Chest]:
        choices : list[type[State[Chest]]] = [BiteWindup, GemRain, CoinVolley]
        state_cls = choices[self._attack_index % len(choices)]
        self._attack_index += 1
        return state_cls()

    def front_area(self, width : float, height : float, overlap : float) -> Rect:
        box = self.rect
        if self.facing > 0:
            x = box.right - overlap
        else:
            x = box.left + overlap - width
        return Rect(round(x), round(box.bottom - height), round(width), round(height))

    def begin_attack(self, damage : int, knockback : tuple[float, float]) -> None:
        self._attack_spec = (damage, knockback)
        self.strike.reset()

    def hit_area(self, area : Rect, world : World) -> None:
        self.strike.sweep(area, world)

    def subscribe(self, listener : Callable[[ChestEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : ChestEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        if not self.alive or self.health is None or self.health.locked:
            SoundBank.shared().play(SoundCue.DULL_HIT)
            return HitResult.IGNORED
        if isinstance(attack.source, (GemDecoy, CoinProjectile)):
            return HitResult.IGNORED
        if attack.damage > 0 and not attack.resonant and (not self.pearl_exposed or not self._hits_pearl(attack)):
            SoundBank.shared().play(SoundCue.DULL_HIT)
            return HitResult.IGNORED
        result = super().receive_hit(attack)
        if result.landed:
            SoundBank.shared().play(SoundCue.CLEAN_HIT)
        else:
            SoundBank.shared().play(SoundCue.DULL_HIT)
        return result

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.machine.update(dt)
        super().update(dt, world)
        if self.body is not None:
            half_w = self.body.size.x / 2
            clamped_x = self.arena.clamp_x(self.center.x, half_w)
            self.position.x = clamped_x - half_w

    @override
    def _on_health(self, event : HealthEvent, amount : float) -> None:
        super()._on_health(event, amount)
        if self.health is None:
            return
        if event == HealthEvent.DIED:
            self.health.locked = True
            self.machine.change(ChestDissolve())
            return
        if event == HealthEvent.DAMAGED and self.health.alive:
            frac = self.health.fraction
            if not self.in_last_breath and frac <= T.LAST_BREATH_AT:
                if not self.in_phase_two:
                    self.in_phase_two = True
                self.machine.change(LastBreath())
            elif not self.in_phase_two and frac <= T.PHASE_TWO_AT:
                self.machine.change(PhaseTwoTransform())

    def _hits_pearl(self, attack : Attack) -> bool:
        pearl_box = self.pearl_rect()
        source = attack.source
        if source is not None:
            weapon = getattr(source, "weapon", None)
            if isinstance(weapon, TuningFork) and weapon.phase == WeaponPhase.ACTIVE and weapon.current is not None:
                return TuningFork.hitbox(source, weapon.current).colliderect(pearl_box)
        if self.world is not None and attack.origin is not None:
            for entity in self.world.entities:
                if isinstance(entity, SoundWave) and (entity.origin - attack.origin).length_squared() <= 4.0:
                    return entity.hits_point(self.pearl_world_position(), pearl_box)
        if attack.origin is None:
            return True
        pearl_center = self.pearl_world_position()
        return (
            pearl_box.collidepoint(round(attack.origin.x), round(attack.origin.y))
            or (attack.origin - pearl_center).length() <= T.PEARL_HIT_RADIUS
        )

    def _build_attack(self) -> Attack:
        damage, knockback = self._attack_spec
        return Attack(
            origin=self.center,
            parryable=True,
            source=self,
            damage=damage,
            knockback=Vector2(knockback),
            knockback_time=0.22,
            on_parried=self._on_bite_parried,
        )

    def _on_bite_parried(self, _defender : Entity) -> None:
        if self.body is not None:
            self.body.velocity.x = -self.facing * 140.0
        self.stun(T.PARRY_STUN)


class MirrorChest(RiggedCreature):
    '''Reflejo señuelo de El Cofre en la fase 2: invulnerable y siempre opaco al golpearlo.'''

    DRAW_LAYER : int = 9
    VANISH_TIME : float = 0.45

    arena : ArenaBounds
    vanishing : bool
    _fade : float

    def __init__(self, position : Vector2, skeleton : Skeleton, arena : ArenaBounds, facing : int = 1) -> None:
        body = Body(size=Vector2(T.BODY_SIZE), max_fall=1400.0)
        super().__init__(
            position,
            skeleton,
            ChestClips.all(),
            ChestClips.IDLE,
            body,
            health=None,
            facing=facing,
        )
        self.arena = arena
        self.opacity = T.MIRROR_OPACITY
        self.vanishing = False
        self._fade = 0.0
        self.skeleton_visual.set_part_hidden(ChestRig.CROWN_F2, False)

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.alive and not self.vanishing else None

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        SoundBank.shared().play(SoundCue.DULL_HIT)
        return HitResult.IGNORED

    def sync_with(self, real : Chest) -> None:
        if self.vanishing:
            return
        self.facing = -real.facing
        self.play(real.state, restart=False)

    def vanish(self) -> None:
        self.vanishing = True

    @override
    def update(self, dt : float, world : World) -> None:
        if self.vanishing:
            self._fade += dt
            self.opacity = max(0.0, T.MIRROR_OPACITY * (1.0 - self._fade / self.VANISH_TIME))
            if self._fade >= self.VANISH_TIME:
                world.add(MistEffect(world.vfx, self.center, 8, 34, 0.45, T.PEARL_ACCENT, frames=5))
                self.kill()
                return
        super().update(dt, world)
        if self.body is not None:
            half_w = self.body.size.x / 2
            clamped_x = self.arena.clamp_x(self.center.x, half_w)
            self.position.x = clamped_x - half_w
