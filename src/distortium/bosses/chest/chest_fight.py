from __future__ import annotations

import random
from typing import override

from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.boss_fight import BossFight
from distortium.bosses.chest.chest import Chest, MirrorChest
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.effects import RingEffect
from distortium.entities.player import Player
from distortium.entities.state_machine import State, StateMachine
from distortium.shared.timer import Timer
from distortium.world.base import World


class ChestFight(BossFight):
    '''Director de la pelea del jefe 2 (买椟还珠): fases, cofre espejo, último aliento y disolución.'''

    world : World
    player : Player
    arena : ArenaBounds
    chest_spawn_x : float
    chest_skeleton : Skeleton
    rng : random.Random
    chest : Chest
    mirror : MirrorChest | None
    events : set[ChestEvent]
    machine : StateMachine[ChestFight]
    elapsed : float

    def __init__(
            self,
            world : World,
            player : Player,
            arena : ArenaBounds,
            chest_spawn_x : float,
            chest_skeleton : Skeleton,
            rng : random.Random | None = None,
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.chest_spawn_x = chest_spawn_x
        self.chest_skeleton = chest_skeleton
        self.rng = rng if rng is not None else random.Random()
        self.mirror = None
        self.events = set()
        self.elapsed = 0.0
        self.chest = self._spawn_chest()
        self.machine = StateMachine(self, ChestPhaseOne())

    @property
    def phase(self) -> str:
        return self.machine.state.NAME

    @property
    def boss_fraction(self) -> float:
        health = self.chest.health
        return health.fraction if health is not None and self.chest.alive else 0.0

    @property
    def boss_name(self) -> str:
        return "El Cofre"

    @property
    def boss_proverb(self) -> str:
        return "买椟还珠"

    @property
    def boss_translation(self) -> str:
        return "Comprar el cofre y devolver la perla"

    @property
    def regen_fraction(self) -> float:
        return 0.0

    @property
    def finished(self) -> bool:
        return self.machine.is_in(ChestVictoryPhase)

    @property
    @override
    def cleared(self) -> bool:
        return self.finished and not self.chest.alive

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        self.machine.update(dt)

    def spawn_mirror(self) -> MirrorChest:
        size = Vector2(T.BODY_SIZE)
        mirror_center_x = self.arena.clamp_x(2 * self.arena.center_x - self.chest.center.x, size.x / 2 + 12.0)
        position = Vector2(mirror_center_x - size.x / 2, self.arena.floor_y - size.y)
        mirror = MirrorChest(position, self.chest_skeleton, self.arena, facing=-self.chest.facing)
        self.mirror = mirror
        self.world.add(mirror)
        self.world.add(RingEffect(self.world.vfx, mirror.center, 8, 52, 0.35, T.PEARL_ACCENT, width=2, frames=6))
        return mirror

    def swap_sides(self) -> None:
        if self.mirror is None or not self.mirror.alive or not self.chest.can_swap:
            return
        chest_x = self.chest.position.x
        mirror_x = self.mirror.position.x
        self.chest.position.x = mirror_x
        self.mirror.position.x = chest_x
        self.chest.face(self.player.center.x)
        self.mirror.sync_with(self.chest)
        self.world.add(RingEffect(self.world.vfx, self.chest.center, 6, 40, 0.25, T.TELEGRAPH_GOLD, width=2, frames=5))
        self.world.add(RingEffect(self.world.vfx, self.mirror.center, 6, 40, 0.25, T.PEARL_ACCENT, width=2, frames=5))

    def vanish_mirror(self) -> None:
        if self.mirror is not None and self.mirror.alive:
            self.mirror.vanish()
        self.mirror = None

    def clear_decoys(self) -> None:
        for entity in self.world.entities:
            if isinstance(entity, (GemDecoy, CoinProjectile, FloorMark)):
                entity.kill()

    def _spawn_chest(self) -> Chest:
        size = Vector2(T.BODY_SIZE)
        position = Vector2(self.chest_spawn_x - size.x / 2, self.arena.floor_y - size.y)
        chest = Chest(position, self.chest_skeleton, self.player, self.arena, self.rng)
        chest.subscribe(self.events.add)
        self.world.add(chest)
        return chest


class ChestFightPhase(State[ChestFight]):
    '''Fase base del director de El Cofre.'''

    NAME : str = "fase"

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        owner.events.clear()


class ChestPhaseOne(ChestFightPhase):
    '''Fase 1: El Cofre pelea solo con la corona oculta.'''

    NAME = "fase1"

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        if ChestEvent.DISSOLVED in owner.events or not owner.chest.alive:
            return ChestVictoryPhase()
        if ChestEvent.LAST_BREATH in owner.events:
            return ChestLastBreathPhase()
        if ChestEvent.PHASE_TWO in owner.events:
            return ChestPhaseTwo()
        return None


class ChestPhaseTwo(ChestFightPhase):
    '''Fase 2: aparece el cofre espejo simétrico e intercambian lados periódicamente.'''

    NAME = "fase2"

    swap_timer : Timer

    def __init__(self) -> None:
        self.swap_timer = Timer(T.MIRROR_SWAP_TIME)

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        super().enter(owner, machine)
        owner.spawn_mirror()
        self.swap_timer.start()

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        if ChestEvent.DISSOLVED in owner.events or not owner.chest.alive:
            owner.vanish_mirror()
            return ChestVictoryPhase()
        if ChestEvent.LAST_BREATH in owner.events:
            owner.vanish_mirror()
            return ChestLastBreathPhase()
        if owner.mirror is not None and owner.mirror.alive:
            owner.mirror.sync_with(owner.chest)
            if owner.chest.can_swap:
                half_w = T.BODY_SIZE[0] / 2
                mirror_cx = owner.arena.clamp_x(2 * owner.arena.center_x - owner.chest.center.x, half_w + 12.0)
                owner.mirror.position.x = mirror_cx - half_w
        self.swap_timer.update(dt)
        if not self.swap_timer.active:
            owner.swap_sides()
            self.swap_timer.start()
        return None


class ChestLastBreathPhase(ChestFightPhase):
    '''Último aliento: el cofre sin ornamentos expone la perla opaca hasta caer.'''

    NAME = "ultimo_aliento"

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        super().enter(owner, machine)
        owner.vanish_mirror()

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        if ChestEvent.DISSOLVED in owner.events or not owner.chest.alive:
            return ChestVictoryPhase()
        return None


class ChestVictoryPhase(ChestFightPhase):
    '''Victoria: el cofre se disuelve en polvo dorado y la arena queda despejada.'''

    NAME = "victoria"

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        super().enter(owner, machine)
        owner.vanish_mirror()
        owner.clear_decoys()

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        return None
