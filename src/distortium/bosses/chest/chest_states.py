from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.bosses.chest.chest_clips import ChestClips as C
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy, TelegraphGlint
from distortium.entities.effects import MistEffect, RingEffect
from distortium.entities.state_machine import State, StateMachine

if TYPE_CHECKING:
    from distortium.bosses.chest.chest import Chest


class ChestState(State["Chest"]):
    '''Estado base de El Cofre: arranca su clip en ``enter`` y provee frenado común.'''

    CLIP : str = C.IDLE

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.play(self.CLIP)

    @staticmethod
    def brake(owner : Chest, dt : float, rate : float = 2400.0) -> None:
        if owner.body is None:
            return
        v = owner.body.velocity
        v.x = max(0.0, v.x - rate * dt) if v.x > 0 else min(0.0, v.x + rate * dt)


class IdleClosed(ChestState):
    '''Cerrado entre maniobras: observa al jugador y elige su próximo ataque.'''

    CLIP = C.IDLE

    duration : float

    def __init__(self, duration : float | None = None) -> None:
        self.duration = -1.0 if duration is None else duration

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        if self.duration < 0.0:
            span = T.IDLE_TIME_F2 if owner.in_phase_two else T.IDLE_TIME
            self.duration = owner.rng.uniform(*span)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        owner.face(owner.target.center.x)
        if machine.time >= self.duration:
            return owner.choose_next_attack()
        return None


class OpenWindow(ChestState):
    '''Tapa abierta tras un ataque: deja expuesta la perla opaca por una ventana limitada.'''

    CLIP = C.OPEN

    duration : float

    def __init__(self, duration : float | None = None) -> None:
        self.duration = -1.0 if duration is None else duration

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        if self.duration < 0.0:
            self.duration = T.OPEN_TIME_F2 if owner.in_phase_two else T.OPEN_TIME
        owner.face(owner.target.center.x)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if machine.time >= self.duration:
            return IdleClosed()
        return None


class BiteWindup(ChestState):
    '''Anticipación de la mordida de tapa con destello dorado parriable.'''

    CLIP = C.BITE_WINDUP

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.face(owner.target.center.x)
        SoundBank.shared().play(SoundCue.GOLDEN_CHIME)
        if owner.world is not None:
            glint_pos = owner.mouth
            owner.world.add(TelegraphGlint(owner.world.vfx, glint_pos, T.TELEGRAPH_GOLD, T.BITE_WINDUP))
            owner.world.add(RingEffect(owner.world.vfx, glint_pos, 8, 36, 0.30, T.TELEGRAPH_GOLD, width=3, frames=6))
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if machine.time >= T.BITE_WINDUP:
            return Bite()
        return None


class Bite(ChestState):
    '''Golpe de mordida hacia adelante: si es rebatido, queda aturdido con la perla expuesta.'''

    CLIP = C.BITE

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.begin_attack(T.BITE_DAMAGE, T.BITE_KNOCKBACK)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        t = machine.time
        if t < T.BITE_ACTIVE:
            if owner.body is not None:
                owner.body.velocity.x = owner.facing * T.BITE_LUNGE_SPEED
            if owner.world is not None:
                owner.hit_area(owner.front_area(T.BITE_REACH[0], T.BITE_REACH[1], 36), owner.world)
        else:
            self.brake(owner, dt)
        if t >= T.BITE_ACTIVE + T.BITE_RECOVER:
            return OpenWindow()
        return None


class ChestStunned(ChestState):
    '''Aturdido tras ser rebatida la mordida: tapa abierta y perla opaca expuesta.'''

    CLIP = C.STUNNED

    duration : float

    def __init__(self, duration : float = T.PARRY_STUN) -> None:
        self.duration = duration

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.pearl_world_position(), 8, 44, 0.32, T.TELEGRAPH_GOLD, width=3, frames=6))
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt, rate=1200.0)
        if machine.time >= self.duration:
            return IdleClosed(0.25)
        return None


class GemRain(ChestState):
    '''Lluvia de gemas señuelo con aviso rojo y marcas en el suelo.'''

    CLIP = C.GEM_RAIN

    spawned : bool

    def __init__(self) -> None:
        self.spawned = False

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.face(owner.target.center.x)
        SoundBank.shared().play(SoundCue.RED_DISSONANCE)
        if owner.world is not None:
            glint_pos = owner.mouth
            owner.world.add(TelegraphGlint(owner.world.vfx, glint_pos, T.TELEGRAPH_RED, T.GEM_RAIN_WINDUP))
            owner.world.add(RingEffect(owner.world.vfx, glint_pos, 10, 42, 0.34, T.TELEGRAPH_RED, width=3, frames=6))
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if not self.spawned and machine.time >= T.GEM_RAIN_WINDUP:
            self.spawned = True
            self._spawn_gems(owner)
        if machine.time >= T.GEM_RAIN_TIME:
            return OpenWindow()
        return None

    @staticmethod
    def _spawn_gems(owner : Chest) -> None:
        if owner.world is None:
            return
        count = T.GEM_RAIN_COUNT_F2 if owner.in_phase_two else T.GEM_RAIN_COUNT
        margin = 72.0
        left = owner.arena.left + margin
        right = owner.arena.right - margin
        span = max(1.0, right - left)
        columns : list[float] = [owner.arena.clamp_x(owner.target.center.x, margin)]
        for index in range(1, count):
            slot = left + span * (index / max(1, count - 1))
            jitter = owner.rng.uniform(-36.0, 36.0)
            columns.append(owner.arena.clamp_x(slot + jitter, margin))
        for idx, col_x in enumerate(columns):
            gem = GemDecoy(
                owner.world.vfx,
                col_x,
                owner.arena.floor_y,
                owner.target,
                variant=idx,
                delay=idx * 0.08,
            )
            gem.attach_mark(owner.world)
            owner.world.add(gem)


class CoinVolley(ChestState):
    '''Lanza monedas doradas rebotadoras por la arena.'''

    CLIP = C.GEM_RAIN

    spawned : bool

    def __init__(self) -> None:
        self.spawned = False

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.face(owner.target.center.x)
        SoundBank.shared().play(SoundCue.GOLDEN_CHIME)
        if owner.world is not None:
            owner.world.add(TelegraphGlint(owner.world.vfx, owner.mouth, T.TELEGRAPH_GOLD, 0.30))
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if not self.spawned and machine.time >= 0.22:
            self.spawned = True
            self._spawn_coins(owner)
        if machine.time >= T.COIN_TOSS_TIME:
            return OpenWindow()
        return None

    @staticmethod
    def _spawn_coins(owner : Chest) -> None:
        if owner.world is None:
            return
        count = T.COIN_COUNT_F2 if owner.in_phase_two else T.COIN_COUNT
        direction = 1 if owner.target.center.x >= owner.center.x else -1
        for idx in range(count):
            speed_x = direction * (T.COIN_SPEED_X + idx * 95.0)
            speed_y = -(T.COIN_SPEED_Y + (idx % 2) * 110.0)
            coin = CoinProjectile(owner.mouth, Vector2(speed_x, speed_y), owner.arena, owner.target)
            owner.world.add(coin)


class PhaseTwoTransform(ChestState):
    '''Transición a fase 2: muestra la corona barroca y convoca al espejo.'''

    CLIP = C.PHASE2

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.in_phase_two = True
        owner.skeleton_visual.set_part_hidden(ChestRig.CROWN_F2, False)
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.center, 12, 72, 0.45, T.TELEGRAPH_GOLD, width=3, frames=8))
            owner.world.add(MistEffect(owner.world.vfx, owner.center, 12, 48, 0.55, T.PEARL_ACCENT, frames=6))
            owner.world.shake(0.35)
        owner.emit(ChestEvent.PHASE_TWO)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        if machine.time >= T.PHASE2_TIME:
            return IdleClosed(0.35)
        return None


class LastBreath(ChestState):
    '''Último aliento: pierde corona y colmillos, quedando una simple caja con la perla expuesta.'''

    CLIP = C.OPEN

    @override
    def enter(self, owner : Chest, machine : StateMachine[Chest]) -> None:
        owner.in_last_breath = True
        owner.skeleton_visual.set_part_hidden(ChestRig.CROWN_F2, True)
        owner.skeleton_visual.set_part_hidden(ChestRig.TEETH_UPPER, True)
        owner.skeleton_visual.set_part_hidden(ChestRig.TEETH_LOWER, True)
        if owner.world is not None:
            owner.world.add(RingEffect(owner.world.vfx, owner.pearl_world_position(), 10, 56, 0.40, T.PEARL_ACCENT, width=3, frames=7))
        owner.emit(ChestEvent.LAST_BREATH)
        super().enter(owner, machine)

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        owner.face(owner.target.center.x)
        return None


class ChestDissolve(ChestState):
    '''Derrota final: el cofre se deshace en polvo dorado.'''

    CLIP = C.DISSOLVE
    PUFF_EVERY : float = 0.16

    puff : float

    def __init__(self) -> None:
        self.puff = 0.0

    @override
    def update(self, owner : Chest, machine : StateMachine[Chest], dt : float) -> State[Chest] | None:
        self.brake(owner, dt)
        k = min(machine.time / T.DISSOLVE_TIME, 1.0)
        owner.opacity = 1.0 - k
        self.puff -= dt
        if self.puff <= 0.0 and owner.world is not None and k < 0.92:
            self.puff = self.PUFF_EVERY
            box = owner.rect
            x = box.left + owner.rng.uniform(0.1, 0.9) * box.width
            y = box.bottom - owner.rng.uniform(0.15, 0.85) * box.height
            owner.world.add(
                MistEffect(
                    owner.world.vfx,
                    Vector2(x, y),
                    10,
                    38,
                    0.95,
                    (242, 206, 116, 210),
                    velocity=Vector2(owner.rng.uniform(-22.0, 22.0), -52.0),
                    squash=0.75,
                )
            )
        if k >= 1.0:
            owner.emit(ChestEvent.DISSOLVED)
            owner.kill()
        return None
