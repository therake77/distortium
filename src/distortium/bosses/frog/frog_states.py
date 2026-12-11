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

if TYPE_CHECKING:
    from distortium.bosses.frog.frog import Frog


class FrogState(State["Frog"]):
    '''Base de los estados de la rana, con ayudas comunes. Cada estado arranca su clip en ``enter``.'''

    CLIP : str = C.IDLE

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.play(self.CLIP)

    @staticmethod
    def brake(owner : Frog, dt : float, rate : float = T.BRAKE) -> None:
        '''Frena en el suelo hasta quedar quieta.'''
        if owner.body is None:
            return
        v = owner.body.velocity
        v.x = max(0.0, v.x - rate * dt) if v.x > 0 else min(0.0, v.x + rate * dt)

    @staticmethod
    def jump_towards(owner : Frog, x : float, speed : float) -> None:
        '''Despega hacia ``x`` (dentro de la arena) para caer ahí con un salto de ``speed`` hacia arriba.'''
        assert owner.body is not None
        airtime = 2.0 * speed / Config.GRAVITY
        vx = (x - owner.center.x) / max(0.1, airtime)
        owner.body.velocity = Vector2(max(-T.SLAM_MAX_SPEED_X, min(T.SLAM_MAX_SPEED_X, vx)), -speed)


# ---------------------------------------------------------------------- espera y elección

class IdleWait(FrogState):
    '''Espera entre ataques mirando al jugador y, pasado un rato, elige el siguiente.'''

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
            return IdleWait.choose_attack(owner)
        return None

    @staticmethod
    def choose_attack(owner : Frog) -> State[Frog]:
        '''En la fase 2, si puede, tapa el cielo. Si no, al azar entre salto, croar, lengua (si el jugador
        está a su alcance y no hay otra lengua afuera) y renacuajos (si no hay demasiados).'''
        if owner.phase_two and owner.cover_cooldown <= 0.0:
            return CoverSky()
        options : list[State[Frog]] = [SlamWindup(), Croak()]
        if owner.count(FrogTongue) == 0 and abs(owner.target_dx()) <= T.TONGUE_MAX_RANGE:
            options.append(TongueAttack())
        if owner.count(Tadpole) < T.TADPOLE_MAX_ALIVE:
            options.append(SpawnTadpoles())
        return owner.rng.choice(options)


# ---------------------------------------------------------------------- lengua

class TongueAttack(FrogState):
    '''Lengua con aviso dorado: si se rebate queda clavada como plataforma y la rana se recupera rápido.'''

    CLIP = C.TONGUE_WINDUP

    struck : bool
    tongue : FrogTongue | None

    def __init__(self) -> None:
        self.struck = False
        self.tongue = None

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.face(owner.target.center.x)
        owner.emit(FrogEvent.WARNED_PARRY)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        if self.tongue is None and owner.world is not None:
            origin = owner.mouth_world()
            direction = owner.target.center - origin
            if direction.length_squared() < 1e-4:
                direction = Vector2(owner.facing, 0.0)
            self.tongue = FrogTongue(origin, direction, owner.sprites.tongue, T.TONGUE_LENGTH, T.TONGUE_WINDUP,
                                     on_pinned=lambda: owner.emit(FrogEvent.TONGUE_PINNED))
            owner.world.add(self.tongue)
        if not self.struck and machine.time >= T.TONGUE_WINDUP:
            self.struck = True
            owner.play(C.TONGUE_STRIKE)
            owner.emit(FrogEvent.TONGUE_LASHED)
        if self.tongue is not None and self.tongue.pinned:
            return IdleWait(T.TONGUE_RECOVER)
        if machine.time >= T.TONGUE_WINDUP + T.TONGUE_STRIKE_TIME + T.TONGUE_RETRACT_TIME + T.TONGUE_RECOVER:
            return IdleWait()
        return None


# ---------------------------------------------------------------------- salto aplastante

class SlamWindup(FrogState):
    '''Anticipación del salto aplastante, con el anillo rojo en la boca: no se puede rebatir.'''

    CLIP = C.JUMP_LOAD

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.face(owner.target.center.x)
        owner.emit(FrogEvent.WARNED_DANGER)
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.mouth_world(), 8, 54, T.SLAM_WINDUP, T.GLINT_DANGER,
                                       width=3, frames=8))
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        if machine.time >= T.SLAM_WINDUP:
            return SlamJump(owner.target.center.x)
        return None


class SlamJump(FrogState):
    '''Salto alto hacia donde estaba el jugador; la sombra (``FloorMark``) marca dónde va a caer. Daña al
    caer encima.'''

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
        self.landing_x = owner.arena.clamp_x(self.target_x, owner.body.size.x / 2 + 8.0)
        self.jump_towards(owner, self.landing_x, T.SLAM_JUMP_SPEED)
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
            self._land(owner)
            owner.emit(FrogEvent.SLAMMED)
            return IdleWait(T.SLAM_RECOVER)
        return None

    @override
    def exit(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        if self.shadow is not None:
            self.shadow.kill()
            self.shadow = None

    @staticmethod
    def _land(owner : Frog) -> None:
        '''Polvo de niebla a los lados (el temblor y el sonido los ponen ``FrogFeedback`` y ``FrogAudio``).'''
        if owner.world is None:
            return
        box = owner.rect
        for side in (-1, 1):
            owner.world.add(MistEffect(owner.world.vfx, Vector2(box.centerx + side * box.width * 0.35, box.bottom - 6),
                                       14, 46, 0.55, T.FOG, velocity=Vector2(side * 80, -14), squash=0.45))


# ---------------------------------------------------------------------- croar y renacuajos

class Croak(FrogState):
    '''Infla el saco vocal y croa: cada ``CROAK_PULL_INTERVAL`` s tira del jugador hacia el centro de la
    arena (con ``knock_back``, que el jugador sostiene por encima de su control).'''

    CLIP = C.CROAK
    CENTER_DEADZONE : float = 8.0           # px: tan cerca del centro ya no tira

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
                    owner.world.add(RingEffect(owner.world.vfx, owner.mouth_world(), 92, 16, 0.45, T.CROAK_RING,
                                               width=3, frames=8))
            if t < T.CROAK_DURATION:
                self.pull_timer -= dt
                if self.pull_timer <= 0.0:
                    self.pull_timer = T.CROAK_PULL_INTERVAL
                    dx = owner.arena.center_x - owner.target.center.x
                    if abs(dx) > self.CENTER_DEADZONE:
                        direction = 1.0 if dx > 0.0 else -1.0
                        owner.target.knock_back(Vector2(direction * T.CROAK_PULL_SPEED, 0.0), T.CROAK_PULL_TIME)
        if machine.time >= T.CROAK_WINDUP + T.CROAK_DURATION + T.CROAK_RECOVER:
            return IdleWait()
        return None


class SpawnTadpoles(FrogState):
    '''Croa y suelta un grupo de renacuajos.'''

    CLIP = C.CROAK
    AFTER : float = 0.4                     # s que se queda quieta después de soltarlos

    spawned : bool

    def __init__(self) -> None:
        self.spawned = False

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        self.brake(owner, dt)
        if not self.spawned and machine.time >= T.TADPOLE_WINDUP:
            self.spawned = True
            owner.spawn_tadpoles()
            owner.emit(FrogEvent.TADPOLES_SPAWNED)
        if machine.time >= T.TADPOLE_WINDUP + self.AFTER:
            return IdleWait()
        return None


# ---------------------------------------------------------------------- fase 2

class CoverSky(FrogState):
    '''Fase 2: salta al centro a tapar el cielo y flota arriba un rato. Golpeada en el aire, cae de espaldas
    (lo decide ``Frog`` al recibir el golpe).'''

    CLIP = C.COVER_SKY
    FLOAT_FROM_VY : float = -140.0          # px/s: desde esta velocidad vertical (subiendo, casi arriba) empieza a flotar
    LAND_AFTER : float = 0.15               # s antes de mirar si ya tocó el suelo
    REST : float = 0.5                      # s de espera al aterrizar

    hold_elapsed : float

    def __init__(self) -> None:
        self.hold_elapsed = 0.0

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        assert owner.body is not None
        center = owner.arena.clamp_x(owner.arena.center_x, owner.body.size.x / 2 + 8.0)
        self.jump_towards(owner, center, T.COVER_SKY_JUMP_SPEED)
        owner.body.gravity_scale = 1.0
        owner.cover_cooldown = T.COVER_SKY_COOLDOWN
        owner.emit(FrogEvent.COVER_SKY_STARTED)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        assert owner.body is not None
        if owner.body.velocity.y >= self.FLOAT_FROM_VY and self.hold_elapsed < T.COVER_SKY_HOLD_TIME:
            owner.body.gravity_scale = T.COVER_SKY_GRAVITY_SCALE
            self.hold_elapsed += dt
        else:
            owner.body.gravity_scale = 1.0
        if machine.time > self.LAND_AFTER and owner.body.contacts.down:
            owner.body.velocity.x = 0.0
            return IdleWait(self.REST)
        return None

    @override
    def exit(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        if owner.body is not None:
            owner.body.gravity_scale = 1.0


class OnBack(FrogState):
    '''De espaldas, pataleando (cayó del cielo o la aturdió el acorde): la ventana para castigar.'''

    CLIP = C.ON_BACK
    BRAKE : float = 1400.0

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
        self.brake(owner, dt, rate=self.BRAKE)
        if machine.time >= self.duration:
            return IdleWait(0.3)
        return None


class Dissolve(FrogState):
    '''Llegó a 0: se deshace en niebla violácea mientras se abre el cielo del pozo. Al terminar avisa
    ``DISSOLVED`` y desaparece.'''

    CLIP = C.DISSOLVE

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
            self.puff = T.DISSOLVE_PUFF_EVERY
            box = owner.rect
            point = Vector2(box.left + owner.rng.uniform(0.1, 0.9) * box.width,
                            box.bottom - owner.rng.uniform(0.2, 0.9) * box.height)
            owner.world.add(MistEffect(owner.world.vfx, point, 14, 44, 1.2, T.FOG,
                                       velocity=Vector2(owner.rng.uniform(-16, 16), -48), squash=0.8))
        if k >= 1.0:
            owner.emit(FrogEvent.DISSOLVED)
            owner.kill()
        return None
