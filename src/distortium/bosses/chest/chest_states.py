from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.bosses.chest.chest_clips import ChestClips as C
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy, GemRainTally
from distortium.entities.effects import MistEffect, RingEffect
from distortium.entities.state_machine import State, StateMachine

if TYPE_CHECKING:
    from distortium.bosses.chest.chest import Chest


class ChestState(State["Chest"]):
    '''Base de los estados del cofre, con ayudas comunes. Cada estado arranca su clip en ``enter``.

    ``EXPOSED``: la tapa está abierta y la perla a la vista (es lo único que se puede golpear; ver
    ``Chest.hurtbox``).
    '''

    CLIP : str = C.IDLE
    EXPOSED : bool = False

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.play(self.CLIP)

    @staticmethod
    def brake(owner : Chest, dt : float, rate : float = 2400.0) -> None:
        '''Frena en el suelo hasta quedar quieto.'''
        if owner.body is None:
            return
        v = owner.body.velocity
        v.x = max(0.0, v.x - rate * dt) if v.x > 0 else min(0.0, v.x + rate * dt)


# ---------------------------------------------------------------------- reposo y ventana

class IdleClosed(ChestState):
    '''Cerrado entre ataques: mira al jugador y, pasado un rato, elige el siguiente ataque (en rueda:
    mordida, lluvia de gemas, monedas).'''

    CLIP = C.IDLE

    duration : float

    def __init__(self, duration : float | None = None) -> None:
        self.duration = -1.0 if duration is None else duration

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        if self.duration < 0:
            self.duration = owner.rng.uniform(*(T.IDLE_TIME_F2 if owner.in_phase_two else T.IDLE_TIME))
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        owner.face(owner.target.center.x)
        if machine.time >= self.duration:
            return owner.next_attack()
        return None


class OpenWindow(ChestState):
    '''La tapa queda abierta después de cada ataque: la perla, expuesta, es la ventana para castigar.'''

    CLIP = C.OPEN
    EXPOSED = True

    duration : float

    def __init__(self, duration : float | None = None) -> None:
        self.duration = -1.0 if duration is None else duration

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        if self.duration < 0:
            self.duration = T.OPEN_TIME_F2 if owner.in_phase_two else T.OPEN_TIME
        owner.face(owner.target.center.x)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        return IdleClosed() if machine.time >= self.duration else None


# ---------------------------------------------------------------------- mordida de tapa (dorada)

class BiteWindup(ChestState):
    '''Anticipación de la mordida: se echa atrás con la tapa alta y destella dorado (se puede rebatir).'''

    CLIP = C.BITE_WINDUP

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.face(owner.target.center.x)
        owner.warn(parryable=True, duration=T.BITE_WINDUP)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        return Bite() if machine.time >= T.BITE_WINDUP else None


class Bite(ChestState):
    '''La tapa muerde hacia adelante con un salto corto. Rebatida, el cofre queda aturdido y abierto
    (``Chest.stun``); si no, queda abierto igual (``OpenWindow``).'''

    CLIP = C.BITE

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.begin_attack(T.BITE_DAMAGE, T.BITE_KNOCKBACK)
        owner.emit(ChestEvent.BIT)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        t = machine.time
        if t < T.BITE_ACTIVE:
            if owner.body is not None:
                owner.body.velocity.x = owner.facing * T.BITE_LUNGE_SPEED
            if owner.world is not None:
                owner.hit_area(owner.front_area(*T.BITE_REACH, T.BITE_OVERLAP), owner.world)
        else:
            self.brake(owner, dt)
        return OpenWindow() if t >= T.BITE_ACTIVE + T.BITE_RECOVER else None


class ChestStunned(ChestState):
    '''Aturdido (le rebatieron la mordida, o el acorde perfecto): ladeado, abierto, con la perla expuesta.'''

    CLIP = C.STUNNED
    EXPOSED = True

    duration : float

    def __init__(self, duration : float) -> None:
        self.duration = duration

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.pearl_point(), 8, 44, 0.32, T.TELEGRAPH_GOLD, width=3, frames=6))
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt, rate=1200.0)
        return IdleClosed(0.25) if machine.time >= self.duration else None


# ---------------------------------------------------------------------- lluvia de gemas (roja)

class GemRain(ChestState):
    '''Destella rojo y escupe gemas señuelo que caen sobre marcas rojas: la primera, sobre el jugador; el
    resto, repartidas por la arena. No se rebaten: se esquivan.'''

    CLIP = C.GEM_RAIN

    spawned : bool

    def __init__(self) -> None:
        self.spawned = False

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.face(owner.target.center.x)
        owner.warn(parryable=False, duration=T.GEM_RAIN_WINDUP)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if not self.spawned and machine.time >= T.GEM_RAIN_WINDUP:
            self.spawned = True
            self._drop_gems(owner)
        return OpenWindow() if machine.time >= T.GEM_RAIN_TIME else None

    @staticmethod
    def columns(owner : Chest) -> list[float]:
        '''Dónde cae cada gema: la primera sobre el jugador; el resto, repartidas con un desvío al azar.'''
        count = T.GEM_RAIN_COUNT_F2 if owner.in_phase_two else T.GEM_RAIN_COUNT
        margin = T.GEM_RAIN_MARGIN
        left, right = owner.arena.left + margin, owner.arena.right - margin
        span = max(1.0, right - left)
        columns = [owner.arena.clamp_x(owner.target.center.x, margin)]
        for index in range(1, count):
            slot = left + span * index / max(1, count - 1)
            columns.append(owner.arena.clamp_x(slot + owner.rng.uniform(-T.GEM_RAIN_JITTER, T.GEM_RAIN_JITTER), margin))
        return columns

    @classmethod
    def _drop_gems(cls, owner : Chest) -> None:
        world = owner.world
        if world is None:
            return
        sprites = owner.sprites
        columns = cls.columns(owner)
        tally = GemRainTally(len(columns), owner.emit)
        owner.emit(ChestEvent.GEM_RAIN_STARTED)
        for index, x in enumerate(columns):
            gem = GemDecoy(world.vfx, sprites.gems[index % len(sprites.gems)], sprites.gem_glint, x,
                           owner.arena.floor_y, owner.target, delay=index * T.GEM_STAGGER, tally=tally)
            gem.place_mark(world)
            world.add(gem)


# ---------------------------------------------------------------------- monedas (doradas)

class CoinVolley(ChestState):
    '''Destella dorado y escupe monedas que rebotan por la arena hacia el jugador. Se pueden rebatir.'''

    CLIP = C.GEM_RAIN

    spawned : bool

    def __init__(self) -> None:
        self.spawned = False

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.face(owner.target.center.x)
        owner.warn(parryable=True, duration=T.COIN_GLINT_TIME)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if not self.spawned and machine.time >= T.COIN_TOSS_DELAY:
            self.spawned = True
            self._toss_coins(owner)
        return OpenWindow() if machine.time >= T.COIN_TOSS_TIME else None

    @staticmethod
    def _toss_coins(owner : Chest) -> None:
        world = owner.world
        if world is None:
            return
        count = T.COIN_COUNT_F2 if owner.in_phase_two else T.COIN_COUNT
        direction = 1 if owner.target.center.x >= owner.center.x else -1
        owner.emit(ChestEvent.COINS_THROWN)
        for index in range(count):
            velocity = Vector2(direction * (T.COIN_SPEED_X + index * T.COIN_SPEED_STEP),
                               -(T.COIN_SPEED_Y + (index % 2) * T.COIN_SPEED_Y_STEP))
            world.add(CoinProjectile(owner.sprites.coin, owner.mouth, velocity, owner.arena, owner.target,
                                     on_bounce=lambda: owner.emit(ChestEvent.COIN_BOUNCED)))


# ---------------------------------------------------------------------- fases y final

class PhaseTwoTransform(ChestState):
    '''A la mitad de la vida se corona: aparece la corona barroca y avisa (``PHASE_TWO``); el director
    de la pelea convoca al espejo.'''

    CLIP = C.PHASE2

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.in_phase_two = True
        owner.skeleton_visual.set_part_hidden(ChestRig.CROWN_F2, False)
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.center, 12, 72, 0.45, T.TELEGRAPH_GOLD, width=3, frames=8))
            owner.world.add(MistEffect(owner.world.vfx, owner.center, 12, 48, 0.55, T.PEARL_ACCENT, frames=6))
        owner.emit(ChestEvent.PHASE_TWO)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        return IdleClosed(0.35) if machine.time >= T.PHASE2_TIME else None


class LastBreath(ChestState):
    '''Último aliento: pierde la corona y los dientes, queda una caja abierta con la perla expuesta y ya
    no ataca. Hasta caer.'''

    CLIP = C.OPEN
    EXPOSED = True

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.in_last_breath = True
        owner.in_phase_two = True
        for part in (ChestRig.CROWN_F2, ChestRig.TEETH_UPPER, ChestRig.TEETH_LOWER):
            owner.skeleton_visual.set_part_hidden(part, True)
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.pearl_point(), 10, 56, 0.40, T.PEARL_ACCENT, width=3, frames=7))
        owner.emit(ChestEvent.LAST_BREATH)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        owner.face(owner.target.center.x)
        return None


class ChestDissolve(ChestState):
    '''Derrota: se deshace en polvo dorado. Al terminar avisa (``DISSOLVED``) y desaparece.'''

    CLIP = C.DISSOLVE

    puff : float

    def __init__(self) -> None:
        self.puff = 0.0

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        k = min(machine.time / T.DISSOLVE_TIME, 1.0)
        owner.opacity = 1.0 - k
        self.puff -= dt
        world = owner.world
        if self.puff <= 0 and world is not None and k < 0.92:
            self.puff = T.DISSOLVE_PUFF_EVERY
            box = owner.rect
            point = Vector2(box.left + owner.rng.uniform(0.1, 0.9) * box.width,
                            box.bottom - owner.rng.uniform(0.15, 0.85) * box.height)
            world.add(MistEffect(world.vfx, point, 10, 38, 0.95, T.DUST,
                                 velocity=Vector2(owner.rng.uniform(-22.0, 22.0), -52.0), squash=0.75))
        if k >= 1.0:
            owner.emit(ChestEvent.DISSOLVED)
            owner.kill()
        return None
