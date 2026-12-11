from __future__ import annotations

import random
from typing import override

from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.boss_fight import BossFight
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.bosses.tiger.pillar import Pillar
from distortium.bosses.tiger.tiger import Tiger
from distortium.bosses.tiger.tiger_audio import TigerAudio
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_feedback import TigerFeedback
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.bosses.tiger.whisperer import Whisperer, WhisperWave
from distortium.entities.effects import RingEffect
from distortium.entities.player import Player
from distortium.entities.state_machine import State, StateMachine
from distortium.world.base import World


class TigerFight(BossFight):
    '''Director de la pelea del jefe 1 (三人成虎): fases, transición, regeneración y final.

    Es una máquina de estados de fases (patrón State):

    - ``TigerPhase`` (fase 1): pelea directa. Al llegar a ``PHASE_TWO_AT`` de vida -> transición. Si ya
      no quedan fases 2 (``final``), se pelea hasta dejarlo en 0 -> victoria.
    - ``TransitionPhase``: el tigre salta al centro, cae y ruge (la onda empuja al jugador al borde);
      suben los pilares con las figuras y, ya arriba, se activa su colisión -> fase 2.
    - ``WhisperPhase`` (fase 2): el tigre queda rendido e inerte; hay ``WHISPER_TIME`` s para acabar con las
      figuras. Termina cuando se acaba el tiempo o cuando caen las tres -> ``RegrowPhase``.
    - ``RegrowPhase``: cada figura que siguió viva le devuelve ``RESTORE_PER_VOICE`` de la vida total
      (desde la mitad: con las tres vuelve lleno) y se desvanece; los pilares bajan y el tigre se levanta
      -> fase 1. Si no sobrevivió ninguna, la pelea queda ``final``: ya no habrá otra fase 2.
    - ``VictoryPhase``: el tigre (ya sin rumores que lo sostengan) llegó a 0: se deshace en niebla. Fin de
      la pelea (``cleared`` cuando terminó).

    La arena puede estar en cualquier lugar del mundo: todo se ubica respecto de ``arena`` (bordes y
    suelo) y de las posiciones absolutas de los pilares y del tigre. La crea ``BossEncounter`` al
    encerrar al jugador (ver ``TigerArenaBuilder``). La muerte del jugador no es asunto de la pelea:
    el jugador cede a la niebla y la escena reconstruye el nivel (``DeathPolicy``).
    '''

    INFO : BossInfo = BossInfo("El Tigre y los Tres que Susurran", "三人成虎", "Tres personas hacen un tigre")

    world : World
    player : Player
    arena : ArenaBounds
    tiger_spawn_x : float
    tiger_skeleton : Skeleton
    figure_skeleton : Skeleton
    pillars : list[Pillar]
    marks : list[FloorMark]
    rng : random.Random
    tiger : Tiger
    figures : list[Whisperer]
    events : set[TigerEvent]
    machine : StateMachine[TigerFight]
    attempts : int                  # cuántos tigres se crearon en esta pelea
    whisper_cycles : int
    final : bool                    # cayeron todas las figuras: ya no hay fase 2, se pelea hasta el final
    elapsed : float                 # s desde que empezó la pelea

    def __init__(
            self,
            world : World,
            player : Player,
            arena : ArenaBounds,
            tiger_spawn_x : float,
            tiger_skeleton : Skeleton,
            figure_skeleton : Skeleton,
            pillars : list[Pillar],
            marks : list[FloorMark],
            rng : random.Random | None = None
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.tiger_spawn_x = tiger_spawn_x
        self.tiger_skeleton = tiger_skeleton
        self.figure_skeleton = figure_skeleton
        self.pillars = pillars
        self.marks = marks
        self.rng = rng if rng is not None else random.Random()
        self.figures = []
        self.events = set()
        self.attempts = 0
        self.whisper_cycles = 0
        self.final = False
        self.elapsed = 0.0
        self.tiger = self._spawn_tiger()
        self.machine = StateMachine(self, TigerPhase())

    # ------------------------------------------------------------------ consultas (HUD, pruebas)

    @property
    @override
    def info(self) -> BossInfo:
        return self.INFO

    @property
    @override
    def phase(self) -> str:
        return self.machine.state.NAME

    @property
    def voices(self) -> int:
        return sum(1 for figure in self.figures if figure.voice)

    @property
    @override
    def boss_fraction(self) -> float:
        health = self.tiger.health
        return health.fraction if health is not None and self.tiger.alive else 0.0

    @property
    @override
    def pending_fraction(self) -> float:
        '''La vida (0..1) que le devolverían las figuras vivas si la fase 2 terminara ahora (para el HUD).'''
        if not self.machine.is_in(WhisperPhase):
            return 0.0
        return self.voices * T.RESTORE_PER_VOICE

    @property
    @override
    def timer_fraction(self) -> float:
        '''Cuánto queda de la fase 2 (1 al empezar, 0 al terminar); 0 fuera de ella.'''
        if not self.machine.is_in(WhisperPhase):
            return 0.0
        return max(0.0, 1.0 - self.machine.time / T.WHISPER_TIME)

    @property
    @override
    def finished(self) -> bool:
        '''El tigre llegó a 0 en la pelea final (puede estar deshaciéndose todavía).'''
        return self.machine.is_in(VictoryPhase)

    @property
    @override
    def cleared(self) -> bool:
        '''El tigre terminó de deshacerse en niebla.'''
        return self.finished and not self.tiger.alive

    # ------------------------------------------------------------------ simulación

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        self.machine.update(dt)

    def clear_waves(self) -> None:
        '''Los susurros en vuelo se deshacen (cuando callan las voces).'''
        for entity in self.world.entities:
            if isinstance(entity, WhisperWave):
                entity.kill()

    def spawn_figures(self) -> None:
        '''Una figura en la cima de cada pilar, inclinada hacia el tigre, con los susurros escalonados.'''
        center = self.arena.center_x
        for index, pillar in enumerate(self.pillars):
            if abs(pillar.center_x - center) < 1:
                facing = self.tiger.facing      # la del medio mira hacia donde mira el tigre
            else:
                facing = 1 if pillar.center_x < center else -1
            delay = T.WAVE_FIRST_DELAY + index * T.WAVE_INTERVAL / len(self.pillars)
            figure = Whisperer(self.figure_skeleton, pillar, self.player, facing, delay,
                               on_whisper=lambda: self.tiger.emit(TigerEvent.WHISPERED))
            self.figures.append(figure)
            self.world.add(figure)

    def _spawn_tiger(self) -> Tiger:
        size = Vector2(T.BODY_SIZE)
        position = Vector2(self.tiger_spawn_x - size.x / 2, self.arena.floor_y - size.y)
        tiger = Tiger(position, self.tiger_skeleton, self.player, self.arena, self.rng)
        tiger.subscribe(self.events.add)
        TigerAudio().bind(tiger)
        TigerFeedback().bind(tiger)
        self.world.add(tiger)
        self.attempts += 1
        return tiger


class FightPhase(State[TigerFight]):
    '''Base de las fases: al entrar se olvidan los avisos del tigre de la fase anterior.'''

    NAME : str = "fase"

    @override
    def enter(self, owner : TigerFight, machine : StateMachine[TigerFight]) -> None:
        owner.events.clear()


class TigerPhase(FightPhase):
    '''Fase 1: pelea directa. Las marcas del suelo se agitan a medida que el tigre se acerca a la mitad.
    En la pelea final (sin más fases 2) no hay marcas: al llegar a 0, victoria.'''

    NAME = "tigre"

    @override
    def update(self, owner : TigerFight, machine : StateMachine[TigerFight], dt : float) -> State[TigerFight] | None:
        health = owner.tiger.health
        assert health is not None
        if owner.final:
            return VictoryPhase() if not health.alive else None
        threshold = health.maximum * T.PHASE_TWO_AT
        lost = (health.maximum - health.current) / max(health.maximum - threshold, 1e-6)
        for mark in owner.marks:
            mark.agitation = max(0.0, min(1.0, lost)) ** 2
        if health.current <= threshold:
            health.set(threshold)       # la fase 2 empieza siempre desde la mitad
            owner.tiger.retreat()
            return TransitionPhase()
        return None


class TransitionPhase(FightPhase):
    '''Cae, ruge y suben los pilares (solo animación); arriba se vuelven sólidos -> fase 2.'''

    NAME = "transicion"

    roar_time : float | None

    def __init__(self) -> None:
        self.roar_time = None

    @override
    def update(self, owner : TigerFight, machine : StateMachine[TigerFight], dt : float) -> State[TigerFight] | None:
        if self.roar_time is None and TigerEvent.ROARED in owner.events:
            self.roar_time = machine.time
            owner.spawn_figures()
            owner.tiger.emit(TigerEvent.PILLARS_RISING)
            for index, pillar in enumerate(owner.pillars):
                pillar.raise_up(T.PILLAR_RISE_TIME, T.PILLAR_RISE_DELAY + index * T.PILLAR_STAGGER)
        if self.roar_time is not None and machine.time - self.roar_time >= T.PILLAR_RISE_DELAY:
            for mark in owner.marks:
                mark.visible = False
        if all(pillar.is_up for pillar in owner.pillars) and owner.tiger.is_down:
            return WhisperPhase()
        return None


class WhisperPhase(FightPhase):
    '''Fase 2: el tigre rendido; ``WHISPER_TIME`` s para acabar con las figuras antes de que lo restauren.'''

    NAME = "susurros"

    @override
    def update(self, owner : TigerFight, machine : StateMachine[TigerFight], dt : float) -> State[TigerFight] | None:
        if all(not figure.alive or figure.dying for figure in owner.figures):
            return RegrowPhase(0)
        if machine.time >= T.WHISPER_TIME:
            return RegrowPhase(owner.voices)
        return None


class RegrowPhase(FightPhase):
    '''Terminó la fase 2: cada figura viva le devuelve ``RESTORE_PER_VOICE`` de la vida y se desvanece;
    los pilares bajan y el tigre se levanta -> fase 1. Sin figuras vivas, la pelea queda ``final``.'''

    NAME = "regeneracion"
    FEED : tuple[int, int, int, int] = (220, 60, 60, 220)

    survivors : int

    def __init__(self, survivors : int) -> None:
        self.survivors = survivors

    @override
    def enter(self, owner : TigerFight, machine : StateMachine[TigerFight]) -> None:
        super().enter(owner, machine)
        health = owner.tiger.health
        assert health is not None
        health.set(health.maximum * (T.PHASE_TWO_AT + self.survivors * T.RESTORE_PER_VOICE))
        owner.whisper_cycles += 1
        owner.final = self.survivors == 0 or owner.whisper_cycles >= T.MAX_WHISPER_CYCLES
        for figure in owner.figures:
            if figure.voice:
                # la voz que quedó le da su parte al tigre: un anillo rojo en la figura y otro en el tigre
                owner.world.add(RingEffect(owner.world.vfx, Vector2(figure.mouth), 6, 40, 0.5, self.FEED, width=3, frames=8))
            figure.vanish()
        if self.survivors > 0:
            owner.world.add(RingEffect(owner.world.vfx, Vector2(owner.tiger.center), 20, 160, 0.7, self.FEED, width=4, frames=10))
            owner.world.shake(0.3 + 0.15 * self.survivors)
        for pillar in owner.pillars:
            pillar.lower(T.PILLAR_LOWER_TIME)
        owner.clear_waves()
        owner.tiger.rise()

    @override
    def update(self, owner : TigerFight, machine : StateMachine[TigerFight], dt : float) -> State[TigerFight] | None:
        if all(pillar.is_down for pillar in owner.pillars) and TigerEvent.RISEN in owner.events:
            owner.figures = []
            for mark in owner.marks:
                mark.visible = not owner.final      # sin más fases 2, ya no hay dónde suban pilares
                mark.agitation = 0.0
            return TigerPhase()
        return None


class VictoryPhase(FightPhase):
    '''Sin voces que lo sostengan, el tigre llegó a 0: se deshace en niebla. Nunca existió.'''

    NAME = "victoria"

    @override
    def enter(self, owner : TigerFight, machine : StateMachine[TigerFight]) -> None:
        super().enter(owner, machine)
        owner.tiger.dissolve()
        owner.clear_waves()

    @override
    def update(self, owner : TigerFight, machine : StateMachine[TigerFight], dt : float) -> State[TigerFight] | None:
        return None         # el final: ``cleared`` cuando el tigre termina de deshacerse
