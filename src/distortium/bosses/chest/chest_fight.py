from __future__ import annotations

import random
from typing import override

from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.boss_fight import BossFight
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.chest.chest import Chest, MirrorChest
from distortium.bosses.chest.chest_audio import ChestAudio
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_feedback import ChestFeedback
from distortium.bosses.chest.chest_sprites import ChestSprites
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy, GemMark
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.effects import RingEffect
from distortium.entities.player import Player
from distortium.entities.state_machine import State, StateMachine
from distortium.shared.timer import Timer
from distortium.world.base import World


class ChestFight(BossFight):
    '''Director de la pelea del jefe 2 (买椟还珠): fases, el cofre espejo, el último aliento y el final.

    Es una máquina de estados de fases (patrón State) que sigue los avisos del cofre (``ChestEvent``):

    - ``ChestPhase`` (fase 1): el cofre pelea solo. Al coronarse (``PHASE_TWO``) -> espejo.
    - ``MirrorPhase`` (fase 2): aparece el espejo del otro lado de la arena, simétrico respecto del centro,
      y cada ``MIRROR_SWAP_TIME`` s intercambian lugares: hay que seguir al verdadero.
    - ``LastBreathPhase``: el espejo se desvanece; el cofre, sin ornamentos, queda abierto hasta caer.
    - ``VictoryPhase``: el cofre llegó a 0 y se deshace; se limpian gemas, monedas y marcas. Fin de la
      pelea (``cleared`` cuando terminó de deshacerse).

    Como ``TigerFight``, todo se ubica respecto de ``arena`` y la crea ``BossEncounter`` al encerrar al
    jugador (ver ``ChestArenaBuilder``).
    '''

    INFO : BossInfo = BossInfo("El Cofre", "买椟还珠", "Comprar el estuche y devolver la perla")

    world : World
    player : Player
    arena : ArenaBounds
    chest_spawn_x : float
    skeleton : Skeleton
    sprites : ChestSprites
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
            skeleton : Skeleton,
            sprites : ChestSprites,
            rng : random.Random | None = None
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.chest_spawn_x = chest_spawn_x
        self.skeleton = skeleton
        self.sprites = sprites
        self.rng = rng if rng is not None else random.Random()
        self.mirror = None
        self.events = set()
        self.elapsed = 0.0
        self.chest = self._spawn_chest()
        self.machine = StateMachine(self, ChestPhase())

    # ------------------------------------------------------------------ consultas (HUD, registros, pruebas)

    @property
    @override
    def info(self) -> BossInfo:
        return self.INFO

    @property
    @override
    def phase(self) -> str:
        return self.machine.state.NAME

    @property
    @override
    def boss_fraction(self) -> float:
        health = self.chest.health
        return health.fraction if health is not None and self.chest.alive else 0.0

    @property
    @override
    def finished(self) -> bool:
        '''El cofre llegó a 0 (aunque todavía se esté deshaciendo).'''
        health = self.chest.health
        return self.machine.is_in(VictoryPhase) or (health is not None and not health.alive)

    @property
    @override
    def cleared(self) -> bool:
        return self.machine.is_in(VictoryPhase) and not self.chest.alive

    # ------------------------------------------------------------------ ciclo

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        self.machine.update(dt)

    # ------------------------------------------------------------------ órdenes (las fases)

    def mirrored_x(self) -> float:
        '''El centro del espejo: simétrico al cofre respecto del centro de la arena.'''
        half = T.BODY_SIZE[0] / 2 + T.MIRROR_MARGIN
        return self.arena.clamp_x(2 * self.arena.center_x - self.chest.center.x, half)

    def spawn_mirror(self) -> MirrorChest:
        size = Vector2(T.BODY_SIZE)
        position = Vector2(self.mirrored_x() - size.x / 2, self.arena.floor_y - size.y)
        self.mirror = MirrorChest(position, self.skeleton, self.arena, facing=-self.chest.facing)
        self.world.add(self.mirror)
        self.world.add(RingEffect(self.world.vfx, self.mirror.center, 8, 52, 0.35, T.PEARL_ACCENT, width=2, frames=6))
        return self.mirror

    def follow_mirror(self) -> None:
        '''El espejo copia al cofre y se queda en su lugar simétrico.'''
        mirror = self.mirror
        if mirror is None or not mirror.alive:
            return
        mirror.mirror(self.chest)
        mirror.position.x = self.mirrored_x() - T.BODY_SIZE[0] / 2

    def swap_sides(self) -> None:
        '''El cofre y el espejo cambian de lugar (no mientras muerde ni en el último aliento).'''
        mirror = self.mirror
        if mirror is None or not mirror.alive or not self.chest.can_swap:
            return
        self.chest.position.x, mirror.position.x = mirror.position.x, self.chest.position.x
        self.chest.face(self.player.center.x)
        mirror.mirror(self.chest)
        self.world.add(RingEffect(self.world.vfx, self.chest.center, 6, 40, 0.25, T.TELEGRAPH_GOLD, width=2, frames=5))
        self.world.add(RingEffect(self.world.vfx, mirror.center, 6, 40, 0.25, T.PEARL_ACCENT, width=2, frames=5))

    def vanish_mirror(self) -> None:
        if self.mirror is not None and self.mirror.alive:
            self.mirror.vanish()
        self.mirror = None

    def clear_hazards(self) -> None:
        '''Se lleva las gemas, las monedas y las marcas que queden.'''
        for entity in self.world.entities:
            if isinstance(entity, (GemDecoy, CoinProjectile, GemMark)):
                entity.kill()

    def _spawn_chest(self) -> Chest:
        size = Vector2(T.BODY_SIZE)
        position = Vector2(self.chest_spawn_x - size.x / 2, self.arena.floor_y - size.y)
        chest = Chest(position, self.skeleton, self.sprites, self.player, self.arena, self.rng)
        chest.subscribe(self.events.add)
        ChestAudio().bind(chest)
        ChestFeedback().bind(chest)
        self.world.add(chest)
        return chest


class FightPhase(State[ChestFight]):
    '''Base de las fases: al entrar se olvidan los avisos del cofre de la fase anterior.'''

    NAME : str = "fase"

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        owner.events.clear()

    @staticmethod
    def ending(owner : ChestFight) -> State[ChestFight] | None:
        '''Lo que interrumpe cualquier fase: la muerte del cofre o su último aliento.'''
        if ChestEvent.DISSOLVED in owner.events or owner.finished:
            return VictoryPhase()
        if ChestEvent.LAST_BREATH in owner.events:
            return LastBreathPhase()
        return None


class ChestPhase(FightPhase):
    '''Fase 1: el cofre pelea solo, sin corona.'''

    NAME = "cofre"

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        following = self.ending(owner)
        if following is not None:
            return following
        return MirrorPhase() if ChestEvent.PHASE_TWO in owner.events else None


class MirrorPhase(FightPhase):
    '''Fase 2: el espejo, del otro lado, y cambios de lugar periódicos.'''

    NAME = "espejo"

    swap : Timer

    def __init__(self) -> None:
        self.swap = Timer(T.MIRROR_SWAP_TIME)

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        super().enter(owner, machine)
        owner.spawn_mirror()
        self.swap.start()

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        following = self.ending(owner)
        if following is not None:
            return following
        owner.follow_mirror()
        self.swap.update(dt)
        if not self.swap.active:
            owner.swap_sides()
            self.swap.start()
        return None

    @override
    def exit(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        owner.vanish_mirror()


class LastBreathPhase(FightPhase):
    '''Último aliento: sin espejo; el cofre abierto hasta caer.'''

    NAME = "ultimo_aliento"

    @override
    def update(self, owner : ChestFight, machine : StateMachine[ChestFight], dt : float) -> State[ChestFight] | None:
        return VictoryPhase() if ChestEvent.DISSOLVED in owner.events or owner.finished else None


class VictoryPhase(FightPhase):
    '''El cofre cayó: se deshace en polvo dorado y la arena queda limpia.'''

    NAME = "victoria"

    @override
    def enter(self, owner : ChestFight, machine : StateMachine[ChestFight]) -> None:
        super().enter(owner, machine)
        owner.vanish_mirror()
        owner.clear_hazards()
