from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.bosses.tiger.tiger_clips import TigerClips as C
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.entities.attack import Attack
from distortium.entities.effects import MistEffect, RingEffect, ShockwaveEffect
from distortium.entities.state_machine import State, StateMachine
from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.bosses.tiger.tiger import Tiger


class TigerState(State["Tiger"]):
    '''Base de los estados del tigre, con ayudas comunes. Cada estado arranca su clip en ``enter``.'''

    CLIP : str = C.IDLE

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        owner.play(self.CLIP)

    @staticmethod
    def brake(owner : Tiger, dt : float, rate : float = 2400.0) -> None:
        '''Frena en el suelo hasta quedar quieto.'''
        if owner.body is None:
            return
        v = owner.body.velocity
        v.x = max(0.0, v.x - rate * dt) if v.x > 0 else min(0.0, v.x + rate * dt)

    @staticmethod
    def landing_effects(owner : Tiger, strength : float) -> None:
        '''Polvo de niebla al pisar fuerte y un temblor de pantalla.'''
        if owner.world is None:
            return
        box = owner.rect
        for side in (-1, 1):
            owner.world.add(MistEffect(owner.world.vfx, Vector2(box.centerx + side * box.width * 0.35, box.bottom - 6), 14, 48, 0.6,
                                       (210, 204, 198, 190), velocity=Vector2(side * 70, -10), squash=0.4))
        owner.world.shake(strength)


# ---------------------------------------------------------------------- fase 1: acecho y elección

class Stalk(TigerState):
    '''Acecha: se acerca caminando (o espera) mirando al jugador y, pasado un rato, elige un ataque.'''

    CLIP = C.WALK

    duration : float

    def __init__(self, duration : float | None = None) -> None:
        self.duration = -1.0 if duration is None else duration

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        if self.duration < 0:
            self.duration = owner.rng.uniform(*T.STALK_TIME)
        owner.play(C.IDLE)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        assert owner.body is not None
        owner.face(owner.target.center.x)
        if abs(owner.target_dx()) > T.SWIPE_RANGE * 0.8:
            owner.body.velocity.x = owner.facing * T.WALK_SPEED
            owner.play(C.WALK, restart=False)
        else:
            self.brake(owner, dt)
            owner.play(C.IDLE, restart=False)
        if machine.time >= self.duration:
            return Stalk.choose_attack(owner)
        return None

    @staticmethod
    def choose_attack(owner : Tiger) -> State[Tiger]:
        distance = abs(owner.target_dx())
        roll = owner.rng.random()
        if distance <= T.SWIPE_RANGE:
            return Swipe()
        if distance >= T.CHARGE_MIN_DISTANCE:
            return PounceWindup() if roll < T.POUNCE_CHANCE else ChargeWindup()
        # Distancia media: salta o se acerca un poco más
        return PounceWindup() if roll < 0.5 else Stalk(0.4)


# ---------------------------------------------------------------------- zarpazo

class Swipe(TigerState):
    '''Zarpazo: se alza con la garra arriba (``SWIPE_WINDUP``), barre delante suyo y se queda expuesto.'''

    CLIP = C.SWIPE

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        owner.face(owner.target.center.x)
        owner.begin_attack(T.SWIPE_DAMAGE, T.SWIPE_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt)
        t = machine.time
        if T.SWIPE_WINDUP <= t < T.SWIPE_WINDUP + T.SWIPE_ACTIVE and owner.world is not None:
            owner.hit_area(owner.front_area(T.SWIPE_REACH[0], T.SWIPE_REACH[1], 60), owner.world)
        if t >= T.SWIPE_WINDUP + T.SWIPE_ACTIVE + T.SWIPE_RECOVER:
            return Stalk()
        return None


# ---------------------------------------------------------------------- embestida

class ChargeWindup(TigerState):
    '''Anticipación de la embestida: se agacha temblando con la cola en alto.'''

    CLIP = C.CHARGE_WINDUP

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        owner.face(owner.target.center.x)
        super().enter(owner, machine)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt)
        if machine.time >= T.CHARGE_WINDUP:
            return Charge(owner.target.center.x)
        return None


class Charge(TigerState):
    '''Embestida baja a lo ancho de la arena. Se puede saltar por encima (``CHARGE_HEIGHT``) o rebatir.
    Sigue de largo después de pasar al jugador; si choca con el borde queda aturdido.'''

    CLIP = C.CHARGE

    stop_x : float

    def __init__(self, target_x : float) -> None:
        self.stop_x = target_x

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        self.stop_x += owner.facing * T.CHARGE_OVERSHOOT
        owner.begin_attack(T.CHARGE_DAMAGE, T.CHARGE_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        assert owner.body is not None
        contacts = owner.body.contacts
        if machine.time > 0.05 and (contacts.right if owner.facing > 0 else contacts.left):
            self.landing_effects(owner, 0.5)
            owner.stun(T.CHARGE_WALL_STUN)
            return None
        owner.body.velocity.x = owner.facing * T.CHARGE_SPEED
        if owner.world is not None:
            box = owner.rect
            front = Rect(box.centerx if owner.facing > 0 else box.left, box.bottom - T.CHARGE_HEIGHT,
                         box.width // 2, T.CHARGE_HEIGHT)
            owner.hit_area(front, owner.world)
        passed = (owner.center.x - self.stop_x) * owner.facing >= 0
        if passed or machine.time >= T.CHARGE_MAX_TIME:
            return Recover(T.CHARGE_RECOVER)
        return None


class Recover(TigerState):
    '''Frena y se queda quieto un momento (ventana para castigar) antes de volver a acechar.'''

    CLIP = C.IDLE

    duration : float

    def __init__(self, duration : float) -> None:
        self.duration = duration

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt, rate=1600.0)
        return Stalk() if machine.time >= self.duration else None


# ---------------------------------------------------------------------- salto

class PounceWindup(TigerState):
    '''Anticipación del salto: se recoge sobre las patas traseras.'''

    CLIP = C.POUNCE_WINDUP

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        owner.face(owner.target.center.x)
        super().enter(owner, machine)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt)
        if machine.time >= T.POUNCE_WINDUP:
            return Leap(owner.target.center.x, T.POUNCE_JUMP_SPEED, harmful=True)
        return None


class Leap(TigerState):
    '''En el aire hacia ``target_x`` (fijado al despegar). Si ``harmful``, daña al caer encima del
    jugador. ``then`` decide a qué estado pasa al aterrizar (por defecto, la recuperación del salto).'''

    CLIP = C.POUNCE_AIR
    MAX_SPEED_X : float = 950.0

    target_x : float
    jump_speed : float
    harmful : bool
    then : State[Tiger] | None

    def __init__(self, target_x : float, jump_speed : float, harmful : bool, then : State[Tiger] | None = None) -> None:
        self.target_x = target_x
        self.jump_speed = jump_speed
        self.harmful = harmful
        self.then = then

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        assert owner.body is not None
        margin = owner.body.size.x / 2 + 8
        target = owner.arena.clamp_x(self.target_x, margin)
        airtime = 2 * self.jump_speed / Config.GRAVITY
        vx = (target - owner.center.x) / airtime
        owner.body.velocity = Vector2(max(-self.MAX_SPEED_X, min(self.MAX_SPEED_X, vx)), -self.jump_speed)
        owner.face(target)
        if self.harmful:
            owner.begin_attack(T.POUNCE_DAMAGE, T.POUNCE_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        assert owner.body is not None
        if self.harmful and owner.world is not None and owner.body.velocity.y > 0:
            owner.hit_area(owner.rect, owner.world)
        if machine.time > 0.1 and owner.body.contacts.down:
            owner.body.velocity.x = 0.0
            self.landing_effects(owner, 0.35)
            return self.then if self.then is not None else Land()
        return None


class Land(TigerState):
    '''Aterrizó agachado: se endereza despacio (ventana para castigar).'''

    CLIP = C.LAND

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt)
        return Stalk() if machine.time >= T.POUNCE_RECOVER else None


# ---------------------------------------------------------------------- aturdido

class Stunned(TigerState):
    '''Aturdido (rebatido o tras chocar con el borde): cabeza gacha, no ataca.'''

    CLIP = C.STUNNED

    duration : float

    def __init__(self, duration : float) -> None:
        self.duration = duration

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt, rate=900.0)
        return Stalk(0.25) if machine.time >= self.duration else None


# ---------------------------------------------------------------------- transición

class Retreat(TigerState):
    '''Llegó a la mitad: salta al centro de la arena (si no está ahí) y cae derrotado.'''

    CLIP = C.IDLE
    NEAR_CENTER : float = 40.0

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        assert owner.body is not None
        if not owner.body.contacts.down and machine.time < 2.0:
            return None         # espera a estar en el suelo (podía estar saltando)
        center = owner.arena.center_x
        if abs(owner.center.x - center) <= self.NEAR_CENTER:
            owner.body.velocity.x = 0.0
            return Collapse()
        return Leap(center, T.RETREAT_JUMP_SPEED, harmful=False, then=Collapse())


class Collapse(TigerState):
    '''Cae derrotado: se le doblan las patas y queda tendido; después ruge.'''

    CLIP = C.COLLAPSE

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt)
        if machine.time >= T.COLLAPSE_TIME:
            return Roar()
        return None


class Roar(TigerState):
    '''Ruge tendido: la onda de choque sale a los lados y empuja al jugador hacia el borde de la arena.'''

    CLIP = C.ROAR

    released : bool
    pushed : bool

    def __init__(self) -> None:
        self.released = False
        self.pushed = False

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        t = machine.time - T.ROAR_DELAY
        if t >= 0 and not self.released:
            self.released = True
            if owner.world is not None:
                owner.world.add(ShockwaveEffect(owner.world.vfx, owner.mouth, T.ROAR_WAVE_SPEED, 0.9, 220, (236, 228, 220, 230)))
                owner.world.add(RingEffect(owner.world.vfx, owner.mouth, 10, 90, 0.5, (220, 60, 60, 200), width=4, frames=10))
                owner.world.shake(0.8)
            owner.emit(TigerEvent.ROARED)
        if self.released and not self.pushed and abs(owner.target_dx()) <= T.ROAR_WAVE_SPEED * t:
            self.pushed = True
            owner.target.receive_hit(Attack(
                origin=Vector2(owner.arena.center_x, owner.center.y), parryable=False, source=owner,
                knockback=Vector2(T.ROAR_PUSH_SPEED, 260.0), knockback_time=T.ROAR_TIME,
            ))
        if machine.time >= T.ROAR_DELAY + T.ROAR_TIME:
            owner.emit(TigerEvent.DOWN)
            return Lying()
        return None


# ---------------------------------------------------------------------- fase 2

class Lying(TigerState):
    '''Tendido entre los pilares, respirando. Si el jugador pasa cerca por el suelo, lanza un zarpazo.'''

    CLIP = C.LYING

    cooldown : float

    def __init__(self, cooldown : float = 0.6) -> None:
        self.cooldown = cooldown

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        self.brake(owner, dt)
        if machine.time < self.cooldown:
            return None
        feet = owner.target.rect.bottom
        near_floor = owner.arena.floor_y - feet <= T.LYING_SWIPE_FLOOR_BAND
        if near_floor and abs(owner.target_dx()) <= T.LYING_SWIPE_RANGE:
            return LyingSwipe()
        return None


class LyingSwipe(TigerState):
    '''Zarpazo al ras del suelo sin levantarse: levanta cabeza y garra (anticipación) y barre.'''

    CLIP = C.LYING_SWIPE

    @override
    def enter(self, owner : Tiger, machine : StateMachine[Tiger]) -> None:
        owner.face(owner.target.center.x)
        owner.begin_attack(T.SWIPE_DAMAGE, T.SWIPE_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        t = machine.time
        if T.LYING_SWIPE_WINDUP <= t < T.LYING_SWIPE_WINDUP + T.LYING_SWIPE_ACTIVE and owner.world is not None:
            owner.hit_area(owner.front_area(T.LYING_SWIPE_REACH[0], T.LYING_SWIPE_REACH[1], 70), owner.world)
        if t >= T.LYING_SWIPE_WINDUP + T.LYING_SWIPE_ACTIVE + T.LYING_SWIPE_RECOVER:
            return Lying(T.LYING_SWIPE_COOLDOWN)
        return None


class Rise(TigerState):
    '''Regenerado por completo: se levanta y vuelve a la fase 1.'''

    CLIP = C.RISE

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        if machine.time >= T.RISE_TIME:
            if owner.health is not None:
                owner.health.locked = False
            owner.emit(TigerEvent.RISEN)
            return Stalk(0.4)
        return None


class Dissolve(TigerState):
    '''Se deshace en niebla: se vuelve transparente mientras sube un humo pálido. Al final desaparece.'''

    CLIP = C.DISSOLVE
    PUFF_EVERY : float = 0.22

    puff : float

    def __init__(self) -> None:
        self.puff = 0.0

    @override
    def update(self, owner : Tiger, machine : StateMachine[Tiger], dt : float) -> State[Tiger] | None:
        k = min(machine.time / T.DISSOLVE_TIME, 1.0)
        owner.opacity = 1.0 - k
        self.puff -= dt
        if self.puff <= 0 and owner.world is not None and k < 0.9:
            self.puff = self.PUFF_EVERY
            box = owner.rect
            x = box.left + owner.rng.uniform(0.1, 0.9) * box.width
            y = box.bottom - owner.rng.uniform(0.2, 0.9) * T.LYING_HURTBOX_HEIGHT * 1.6
            owner.world.add(MistEffect(owner.world.vfx, Vector2(x, y), 14, 46, 1.4, (236, 232, 226, 200),
                                       velocity=Vector2(owner.rng.uniform(-15, 15), -45), squash=0.8))
        if k >= 1.0:
            owner.emit(TigerEvent.DISSOLVED)
            owner.kill()
        return None
