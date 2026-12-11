from __future__ import annotations

from collections.abc import Callable
from typing import override

from pygame import Rect, Vector2

from distortium.bosses.boss_fight import BossFight
from distortium.entities.player import Player
from distortium.entities.state_machine import State, StateMachine
from distortium.levels.level_events import ArenaLocked, BossDefeated, CheckpointReached, LevelCompleted, LevelEvents
from distortium.world.base import World, WorldSystem
from distortium.world.ground.ground_layer import TileLayer

FightFactory = Callable[[World, Player, bool], BossFight]


class BossEncounter(WorldSystem):
    '''El encuentro con el jefe de un piso: encierro, pelea y salida (sirve para cualquier jefe).

    Es una máquina de estados (patrón State):

    - ``WaitingForPlayer``: la arena está abierta. Cuando el jugador (vivo) cruza ``entry_x`` -> encerrado.
    - ``ArenaSealed``: se activan los muros invisibles (``gates``, ``TileLayer`` que ya estaban en el
      suelo del nivel con ``collidable`` apagado, como los pilares), se crea la pelea con
      ``start_fight(world, player, instant)`` (para el piso 1, ``TigerArena.start_fight``) y se emiten
      ``ArenaLocked`` y ``CheckpointReached``. ``instant`` es True si el encierro ocurre en el primer
      paso: lo que acompaña al encierro (oscurecer la sala) se aplica sin animación. Cuando la pelea
      queda despejada (``BossFight.cleared``) -> despejado.
    - ``ArenaCleared``: al entrar emite ``BossDefeated`` (con el ``BossInfo`` de la pelea: lo muestra el
      cartel de victoria) y tras una pausa corta (``CLEAR_PAUSE``, o la que pida el jefe con
      ``BossFight.clear_pause``) emite ``LevelCompleted``, una vez.

    El encuentro no sabe qué pasa después de sus eventos. Si el nivel se reconstruye con el jugador en
    el checkpoint (más allá de ``entry_x``), el encierro ocurre en el primer paso: la pelea arranca de
    nuevo sin recorrer el pasillo.
    '''

    CLEAR_PAUSE : float = 1.2

    arena : Rect                # zona de la arena en el mundo (los nuevos límites de la cámara)
    entry_x : float             # línea que el borde izquierdo del jugador debe cruzar
    checkpoint : Vector2        # dónde reaparece el jugador si muere (esquina de la hitbox)
    player : Player
    gates : list[TileLayer]
    start_fight : FightFactory
    events : LevelEvents
    fight : BossFight | None
    world : World | None        # el del último ``update``
    steps : int                 # pasos dados
    machine : StateMachine[BossEncounter]

    def __init__(
            self,
            arena : Rect,
            entry_x : float,
            checkpoint : Vector2,
            player : Player,
            gates : list[TileLayer],
            start_fight : FightFactory,
            events : LevelEvents
        ) -> None:
        self.arena = Rect(arena)
        self.entry_x = entry_x
        self.checkpoint = Vector2(checkpoint)
        self.player = player
        self.gates = list(gates)
        self.start_fight = start_fight
        self.events = events
        self.fight = None
        self.world = None
        self.steps = 0
        for gate in self.gates:
            gate.collidable = False
        self.machine = StateMachine(self, WaitingForPlayer())

    @property
    def phase(self) -> str:
        return self.machine.state.NAME

    @property
    def locked(self) -> bool:
        return self.machine.is_in(ArenaSealed)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.machine.update(dt)
        self.steps += 1

    def player_entered(self) -> bool:
        health = self.player.health
        alive = health is None or health.alive
        return alive and self.player.rect.left >= self.entry_x

    def seal(self) -> None:
        '''Encierra al jugador, arranca la pelea y avisa.'''
        assert self.world is not None
        for gate in self.gates:
            gate.collidable = True
        self.fight = self.start_fight(self.world, self.player, self.steps == 0)
        self.world.add_system(self.fight)
        self.events.emit(ArenaLocked(Rect(self.arena)))
        self.events.emit(CheckpointReached(Vector2(self.checkpoint)))


class EncounterState(State[BossEncounter]):
    NAME : str = "encuentro"


class WaitingForPlayer(EncounterState):
    '''La arena espera abierta a que el jugador entre.'''

    NAME = "esperando"

    @override
    def update(self, owner : BossEncounter, machine : StateMachine[BossEncounter], dt : float) -> State[BossEncounter] | None:
        return ArenaSealed() if owner.player_entered() else None


class ArenaSealed(EncounterState):
    '''Encerrado con el jefe hasta que la pelea quede despejada.'''

    NAME = "encerrado"

    @override
    def enter(self, owner : BossEncounter, machine : StateMachine[BossEncounter]) -> None:
        owner.seal()

    @override
    def update(self, owner : BossEncounter, machine : StateMachine[BossEncounter], dt : float) -> State[BossEncounter] | None:
        return ArenaCleared() if owner.fight is not None and owner.fight.cleared else None


class ArenaCleared(EncounterState):
    '''El jefe se deshizo: tras una pausa, el nivel está completo.'''

    NAME = "despejado"

    reported : bool

    def __init__(self) -> None:
        self.reported = False

    @override
    def enter(self, owner : BossEncounter, machine : StateMachine[BossEncounter]) -> None:
        if owner.fight is not None:
            owner.events.emit(BossDefeated(owner.fight.info))

    @override
    def update(self, owner : BossEncounter, machine : StateMachine[BossEncounter], dt : float) -> State[BossEncounter] | None:
        pause = owner.fight.clear_pause if owner.fight is not None else None
        if not self.reported and machine.time >= (owner.CLEAR_PAUSE if pause is None else pause):
            self.reported = True
            owner.events.emit(LevelCompleted())
        return None
