from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.bosses.frog.frog_clips import FrogClips as C
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.effects import MistEffect, RingEffect
from distortium.entities.state_machine import State, StateMachine
from distortium.shared.config import Config
from distortium.world.backdrops import FLOOR_3

if TYPE_CHECKING:
    from distortium.bosses.frog.frog import Frog


class FrogState(State["Frog"]):
    '''Base de los estados de la rana.'''

    CLIP : str = C.IDLE

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.play(self.CLIP)

    @staticmethod
    def brake(owner : Frog, dt : float, rate : float = 2200.0) -> None:
        if owner.body is None:
            return
        v = owner.body.velocity
        v.x = max(0.0, v.x - rate * dt) if v.x > 0 else min(0.0, v.x + rate * dt)


class IdleWait(FrogState):
    '''Espera entre ataques mirando al jugador y elige el siguiente movimiento.'''

    CLIP = C.IDLE

    duration : float

    def __init__(self, duration : float | None = None) -> None:
        self.duration = -1.0 if duration is None else duration

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        if self.duration < 0:
            self.duration = owner.rng.uniform(*T.IDLE_TIME)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        owner.face(owner.target.center.x)
        if machine.time >= self.duration:
            return self.choose_attack(owner)
        return None

    @staticmethod
    def choose_attack(owner : Frog) -> State[Frog]:
        if owner.phase_two and owner.cover_cooldown <= 0.0:
            return CoverSky()
        options : list[str] = ["slam", "croak"]
        has_tongue = owner.world is not None and any(isinstance(e, FrogTongue) and e.alive for e in owner.world.entities)
        if not has_tongue and abs(owner.target_dx()) <= T.TONGUE_MAX_RANGE:
            options.append("tongue")
        alive_tadpoles = (
            sum(1 for e in owner.world.entities if isinstance(e, Tadpole) and e.alive)
            if owner.world is not None
            else 0
        )
        if alive_tadpoles < T.TADPOLE_MAX_ALIVE:
            options.append("tadpoles")
        pick = owner.rng.choice(options)
        if pick == "tongue":
            return TongueAttack()
        if pick == "croak":
            return Croak()
        if pick == "tadpoles":
            return SpawnTadpoles()
        return SlamWindup()


class TongueAttack(FrogState):
    '''Ataque de lengua con aviso dorado, rebatible para quedar clavada como plataforma.'''

    CLIP = C.TONGUE_WINDUP

    struck : bool
    tongue : FrogTongue | None

    def __init__(self) -> None:
        self.struck = False
        self.tongue = None

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.face(owner.target.center.x)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        if self.tongue is None and owner.world is not None:
            origin = owner.mouth_world()
            direction = owner.target.center - origin
            if direction.length_squared() < 1e-4:
                direction = Vector2(owner.facing, 0.0)
            self.tongue = FrogTongue(
                origin=origin,
                direction=direction,
                max_length=T.TONGUE_LENGTH,
                windup=T.TONGUE_WINDUP,
                sprite=owner.tongue_sprite,
                on_pinned=lambda: owner.emit(FrogEvent.TONGUE_PARRIED),
            )
            owner.world.add(self.tongue)
        if not self.struck and machine.time >= T.TONGUE_WINDUP:
            self.struck = True
            owner.play(C.TONGUE_STRIKE)
        if self.tongue is not None and self.tongue.pinned:
            return IdleWait(T.TONGUE_RECOVER)
        total = T.TONGUE_WINDUP + T.TONGUE_STRIKE_TIME + T.TONGUE_RETRACT_TIME + T.TONGUE_RECOVER
        if machine.time >= total:
            return IdleWait()
        return None


class SlamWindup(FrogState):
    '''Anticipación roja del salto aplastante.'''

    CLIP = C.JUMP_LOAD

    glinted : bool

    def __init__(self) -> None:
        self.glinted = False

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.face(owner.target.center.x)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        if not self.glinted and owner.world is not None:
            self.glinted = True
            owner.world.add(
                RingEffect(owner.world.vfx, owner.mouth_world(), 8, 54, T.SLAM_WINDUP, (220, 60, 60, 225), width=3, frames=8)
            )
        if machine.time >= T.SLAM_WINDUP:
            return SlamJump(owner.target.center.x)
        return None


class SlamJump(FrogState):
    '''Salto alto aplastante con sombra ``FloorMark`` marcando el punto de caída.'''

    CLIP = C.JUMP_AIR

    target_x : float
    landing_x : float
    shadow : FloorMark | None

    def __init__(self, target_x : float) -> None:
        self.target_x = target_x
        self.landing_x = target_x
        self.shadow = None

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        assert owner.body is not None
        margin = owner.body.size.x / 2 + 8.0
        self.landing_x = owner.arena.clamp_x(self.target_x, margin)
        airtime = 2.0 * T.SLAM_JUMP_SPEED / Config.GRAVITY
        vx = (self.landing_x - owner.center.x) / max(0.1, airtime)
        vx = max(-T.SLAM_MAX_SPEED_X, min(T.SLAM_MAX_SPEED_X, vx))
        owner.body.velocity = Vector2(vx, -T.SLAM_JUMP_SPEED)
        owner.face(self.landing_x)
        owner.begin_attack(T.SLAM_DAMAGE, T.SLAM_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        assert owner.body is not None
        if self.shadow is None and owner.world is not None:
            self.shadow = FloorMark(owner.world.vfx, self.landing_x, owner.arena.floor_y)
            self.shadow.agitation = 1.0
            owner.world.add(self.shadow)
        if owner.world is not None and owner.body.velocity.y > 0.0:
            owner.hit_area(owner.rect, owner.world)
        if machine.time > 0.1 and owner.body.contacts.down:
            owner.body.velocity.x = 0.0
            if self.shadow is not None:
                self.shadow.kill()
                self.shadow = None
            if owner.world is not None:
                box = owner.rect
                for side in (-1, 1):
                    owner.world.add(
                        MistEffect(
                            owner.world.vfx,
                            Vector2(box.centerx + side * box.width * 0.35, box.bottom - 6),
                            14,
                            46,
                            0.55,
                            (*FLOOR_3.fog, 200),
                            velocity=Vector2(side * 80, -14),
                            squash=0.45,
                        )
                    )
                owner.world.shake(0.45)
            return IdleWait(T.SLAM_RECOVER)
        return None


class Croak(FrogState):
    '''Saco vocal inflado: onda de atracción hacia el centro usando ``knock_back``.'''

    CLIP = C.CROAK

    emitted : bool
    pull_timer : float

    def __init__(self) -> None:
        self.emitted = False
        self.pull_timer = 0.0

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        t = machine.time - T.CROAK_WINDUP
        if t >= 0.0:
            if not self.emitted:
                self.emitted = True
                owner.emit(FrogEvent.CROAKED)
                if owner.world is not None:
                    owner.world.add(
                        RingEffect(owner.world.vfx, owner.mouth_world(), 92, 16, 0.45, (*FLOOR_3.l4, 220), width=3, frames=8)
                    )
            if t < T.CROAK_DURATION:
                self.pull_timer -= dt
                if self.pull_timer <= 0.0:
                    self.pull_timer = T.CROAK_PULL_INTERVAL
                    dx = owner.arena.center_x - owner.target.center.x
                    if abs(dx) > 8.0:
                        pull_dir = 1.0 if dx > 0.0 else -1.0
                        owner.target.knock_back(Vector2(pull_dir * T.CROAK_PULL_SPEED, 0.0), T.CROAK_PULL_TIME)
        if machine.time >= T.CROAK_WINDUP + T.CROAK_DURATION + T.CROAK_RECOVER:
            return IdleWait()
        return None


class SpawnTadpoles(FrogState):
    '''Invoca un grupo de 3 renacuajos.'''

    CLIP = C.CROAK

    spawned : bool

    def __init__(self) -> None:
        self.spawned = False

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        if not self.spawned and machine.time >= T.TADPOLE_WINDUP:
            self.spawned = True
            owner.spawn_tadpoles()
        if machine.time >= T.TADPOLE_WINDUP + 0.4:
            return IdleWait()
        return None


class CoverSky(FrogState):
    '''Fase 2: salta para tapar el cielo; golpearla en el aire la derriba de espaldas.'''

    CLIP = C.COVER_SKY

    hold_elapsed : float

    def __init__(self) -> None:
        self.hold_elapsed = 0.0

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        assert owner.body is not None
        margin = owner.body.size.x / 2 + 8.0
        center = owner.arena.clamp_x(owner.arena.center_x, margin)
        airtime = 2.0 * T.COVER_SKY_JUMP_SPEED / Config.GRAVITY
        vx = (center - owner.center.x) / max(0.1, airtime)
        owner.body.velocity = Vector2(max(-T.SLAM_MAX_SPEED_X, min(T.SLAM_MAX_SPEED_X, vx)), -T.COVER_SKY_JUMP_SPEED)
        owner.body.gravity_scale = 1.0
        owner.cover_cooldown = T.COVER_SKY_COOLDOWN
        owner.emit(FrogEvent.COVER_SKY_STARTED)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        assert owner.body is not None
        if owner.body.velocity.y >= -140.0 and self.hold_elapsed < T.COVER_SKY_HOLD_TIME:
            owner.body.gravity_scale = T.COVER_SKY_GRAVITY_SCALE
            self.hold_elapsed += dt
        else:
            owner.body.gravity_scale = 1.0
        if machine.time > 0.15 and owner.body.contacts.down:
            owner.body.gravity_scale = 1.0
            owner.body.velocity.x = 0.0
            return IdleWait(0.5)
        return None


class OnBack(FrogState):
    '''Derribada de espaldas tras ser golpeada mientras intentaba tapar el cielo.'''

    CLIP = C.ON_BACK

    duration : float

    def __init__(self, duration : float = T.ON_BACK_DURATION) -> None:
        self.duration = duration

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        if owner.body is not None:
            owner.body.gravity_scale = 1.0
            owner.body.velocity.x = 0.0
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt, rate=1400.0)
        if machine.time >= self.duration:
            return IdleWait(0.3)
        return None


class Dissolve(FrogState):
    '''Al morir se deshace en niebla violácea mientras se abre el cielo del pozo.'''

    CLIP = C.DISSOLVE
    PUFF_EVERY : float = 0.2

    puff : float

    def __init__(self) -> None:
        self.puff = 0.0

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        if owner.body is not None:
            owner.body.gravity_scale = 1.0
            owner.body.velocity.x = 0.0
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        k = min(machine.time / T.DISSOLVE_TIME, 1.0)
        owner.opacity = 1.0 - k
        self.puff -= dt
        if self.puff <= 0.0 and owner.world is not None and k < 0.9:
            self.puff = self.PUFF_EVERY
            box = owner.rect
            x = box.left + owner.rng.uniform(0.1, 0.9) * box.width
            y = box.bottom - owner.rng.uniform(0.2, 0.9) * box.height
            owner.world.add(
                MistEffect(
                    owner.world.vfx,
                    Vector2(x, y),
                    14,
                    44,
                    1.2,
                    (*FLOOR_3.fog, 200),
                    velocity=Vector2(owner.rng.uniform(-16, 16), -48),
                    squash=0.8,
                )
            )
        if k >= 1.0:
            owner.emit(FrogEvent.DISSOLVED)
            owner.kill()
        return None
