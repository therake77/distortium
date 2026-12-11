from __future__ import annotations

import math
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
    LAND_MARGIN : float = 30.0              # px sobre la superficie desde los que vuelve a aterrizar en lo que toque

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        owner.play(self.CLIP)

    @classmethod
    def pass_through_until(cls, owner : Frog, surface_y : float) -> None:
        '''Bajando, atraviesa las demás piezas (las plataformas one-way) hasta estar a ``LAND_MARGIN`` px de la
        superficie a la que apunta: así el salto cae en la pieza elegida y no en la primera que cruza.'''
        assert owner.body is not None
        owner.body.drop_through = owner.body.velocity.y > 0.0 and owner.rect.bottom < surface_y - cls.LAND_MARGIN

    @staticmethod
    def brake(owner : Frog, dt : float, rate : float = T.BRAKE) -> None:
        '''Frena en el suelo hasta quedar quieta.'''
        if owner.body is None:
            return
        v = owner.body.velocity
        v.x = max(0.0, v.x - rate * dt) if v.x > 0 else min(0.0, v.x + rate * dt)

    @staticmethod
    def jump_towards(owner : Frog, x : float, speed : float, surface_y : float | None = None) -> float:
        '''Despega hacia ``x`` para caer ahí, sobre una superficie a la altura ``surface_y`` (por defecto, a la
        de sus pies ahora), con un salto de ``speed`` hacia arriba. Si la superficie queda más alta de lo que
        alcanza ese salto, despega con la fuerza justa para llegar. Devuelve el tiempo de vuelo.'''
        assert owner.body is not None
        drop = 0.0 if surface_y is None else surface_y - owner.rect.bottom
        speed = max(speed, math.sqrt(max(0.0, -2.0 * Config.GRAVITY * drop)) + 60.0)
        airtime = (speed + math.sqrt(speed * speed + 2.0 * Config.GRAVITY * drop)) / Config.GRAVITY
        vx = (x - owner.center.x) / max(0.1, airtime)
        owner.body.velocity = Vector2(max(-T.SLAM_MAX_SPEED_X, min(T.SLAM_MAX_SPEED_X, vx)), -speed)
        return airtime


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
    '''Salto alto hacia donde estaba el jugador y a la pieza que tiene debajo (``Frog.slam_landing``); la sombra
    (``FloorMark``) marca dónde va a caer, sobre la superficie de esa pieza. Daña al caer encima.'''

    CLIP = C.JUMP_AIR

    target_x : float
    landing_x : float
    landing_y : float
    shadow : FloorMark | None

    def __init__(self, target_x : float) -> None:
        self.target_x = target_x
        self.landing_x = target_x
        self.landing_y = 0.0
        self.shadow = None

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        assert owner.body is not None
        self.landing_x, self.landing_y = owner.slam_landing(self.target_x)
        self.jump_towards(owner, self.landing_x, T.SLAM_JUMP_SPEED, self.landing_y)
        owner.face(self.landing_x)
        owner.begin_attack(T.SLAM_DAMAGE, T.SLAM_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        assert owner.body is not None
        self.pass_through_until(owner, self.landing_y)
        if self.shadow is None and owner.world is not None:
            self.shadow = FloorMark(owner.world.vfx, self.landing_x, self.landing_y)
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
        if owner.body is not None:
            owner.body.drop_through = False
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
    '''Infla el saco vocal y croa: cada ``CROAK_PULL_INTERVAL`` s tira del jugador hacia la rana (con
    ``knock_back``, que el jugador sostiene por encima de su control). Nunca lo arrastra al vacío: no tira si
    ya está pegado a la rana ni si el tirón lo sacaría del borde de su pieza.'''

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
                    owner.world.add(RingEffect(owner.world.vfx, owner.mouth_world(), 92, 16, 0.45, T.CROAK_RING,
                                               width=3, frames=8))
            if t < T.CROAK_DURATION:
                self.pull_timer -= dt
                if self.pull_timer <= 0.0:
                    self.pull_timer = T.CROAK_PULL_INTERVAL
                    self._pull(owner)
        if machine.time >= T.CROAK_WINDUP + T.CROAK_DURATION + T.CROAK_RECOVER:
            return IdleWait()
        return None

    @staticmethod
    def _pull(owner : Frog) -> None:
        dx = owner.center.x - owner.target.center.x
        if abs(dx) <= owner.body_half_width + T.CROAK_FROG_GAP:
            return
        direction = 1 if dx > 0.0 else -1
        speed = T.CROAK_PULL_SPEED
        field = owner.field
        if field is not None and field.shard_under(owner.target) is not None:
            # El tirón recorre ``speed * CROAK_PULL_TIME``: se acorta para no sacarlo del borde de su pieza
            allowed = field.room_ahead(owner.target, direction) - T.CROAK_EDGE_MARGIN
            if allowed <= 0.0:
                return
            speed = min(speed, allowed / T.CROAK_PULL_TIME)
        owner.target.knock_back(Vector2(direction * speed, 0.0), T.CROAK_PULL_TIME)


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
    '''Fase 2: salta sobre el trono a tapar el cielo y flota arriba un rato. Golpeada en el aire, cae de
    espaldas (lo decide ``Frog`` al recibir el golpe).

    Desde que empieza a flotar corrige su rumbo hacia el punto sobre el trono (``STEER``): con la gravedad
    reducida el salto dura más de lo previsto y, sin corregir, pasaría de largo y caería al vacío.
    '''

    CLIP = C.COVER_SKY
    FLOAT_FROM_VY : float = -140.0          # px/s: desde esta velocidad vertical (subiendo, casi arriba) empieza a flotar
    LAND_AFTER : float = 0.15               # s antes de mirar si ya tocó el suelo
    REST : float = 0.5                      # s de espera al aterrizar
    STEER : float = 6.0                     # 1/s: cuánto corrige su velocidad horizontal hacia el punto de arriba
    STEER_MAX : float = 700.0               # px/s: tope de esa corrección

    hold_elapsed : float
    spot_x : float
    surface_y : float

    def __init__(self) -> None:
        self.hold_elapsed = 0.0
        self.spot_x = 0.0
        self.surface_y = 0.0

    @override
    def enter(self, owner : Frog, machine : StateMachine[Frog]) -> None:
        assert owner.body is not None
        self.spot_x, self.surface_y = owner.cover_spot()
        self.jump_towards(owner, self.spot_x, T.COVER_SKY_JUMP_SPEED, self.surface_y)
        owner.body.gravity_scale = 1.0
        owner.cover_cooldown = T.COVER_SKY_COOLDOWN
        owner.emit(FrogEvent.COVER_SKY_STARTED)
        super().enter(owner, machine)

    @override
    def update(self, owner : Frog, machine : StateMachine[Frog], dt : float) -> State[Frog] | None:
        assert owner.body is not None
        self.pass_through_until(owner, self.surface_y)
        if owner.body.velocity.y >= self.FLOAT_FROM_VY:
            owner.body.velocity.x = max(-self.STEER_MAX, min(self.STEER_MAX, (self.spot_x - owner.center.x) * self.STEER))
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
            owner.body.drop_through = False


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
    '''Llegó a 0: se deshace en niebla violácea mientras la luna del fondo resplandece. Al terminar avisa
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
