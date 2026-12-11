from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, override

from distortium.challenges.challenge import Challenge
from distortium.challenges.fight_recorder import FightRecorder
from distortium.challenges.records import ChallengeRecords
from distortium.levels.tutorial.tutorial_host import TutorialHost
from distortium.levels.tutorial.tutorial_system import TutorialSystem
from distortium.scenes.death_policy import DeathPolicy
from distortium.scenes.progression import Progression
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.config import Config
from distortium.tutorial.tutorial_layer import TeachesControls
from distortium.ui.combat_hint import StoryCombatHints

if TYPE_CHECKING:
    from distortium.levels.level import Level
    from distortium.scenes.game_flow import GameFlow


class GameMode(ABC):
    '''Cómo se juega la partida en curso (patrón Strategy): cómo empieza, qué pasa al completar un nivel,
    al morir y al abandonar desde la pausa.

    La escena de juego es la misma en todos los modos: ``GameFlow`` le pasa a ``GameSession.mode`` lo que
    avisa el nivel y el modo decide. ``prepare`` se llama con cada nivel recién construido (el desafío
    le engancha su registrador).

    ``begin`` arranca la partida (patrón Template Method): por defecto entra directo a ``first_level``; la
    historia lo sobrescribe para pasar antes por la intro.
    '''

    @property
    @abstractmethod
    def first_level(self) -> str:
        '''El nivel con que empieza la partida.'''

    def begin(self, flow : GameFlow) -> None:
        '''Empieza la partida (el modo ya está en la sesión): entra a ``first_level`` con un fundido.'''
        flow.advance_to(self.first_level)

    def prepare(self, level : Level, flow : GameFlow) -> None:
        '''El nivel se acaba de construir (todavía no dio ningún paso).'''

    @abstractmethod
    def on_level_completed(self, flow : GameFlow) -> None:
        pass

    @abstractmethod
    def on_player_died(self, flow : GameFlow) -> None:
        pass

    @abstractmethod
    def on_abandon(self, flow : GameFlow) -> None:
        '''El jugador eligió "Abandonar" en la pausa.'''


class StoryMode(GameMode):
    '''El modo historia: la intro con viñetas, los pisos en orden (``Progression``) y, después del último,
    el final (un fundido de luz a las viñetas de la mañana, ``GameFlow.play_ending``). Al morir decide la
    ``DeathPolicy`` (hoy ``GameOverPolicy``: la pantalla de derrota). Abandonar vuelve al menú principal:
    por ahora no se guarda el progreso, la historia siempre empieza en el primer piso.

    ``prepare`` instala el tutorial (``TutorialSystem``) en el nivel que lo admite (``TutorialHost``, el piso 1)
    mientras ``Config.TUTORIAL_ENABLED`` y no se haya completado o saltado en esta partida
    (``GameSession.tutorial_done``). Con ``Config.TUTORIAL_SIGNS`` suma además los carteles del pasillo
    (``TeachesControls``) al primer plano del mundo. El desafío nunca instala ninguno de los dos.

    Los jefes de los pisos 1 y 2 sueltan una llave al caer (``FLOOR_KEYS``); la rana no: su final es el
    resplandor de la luna, que ya cubre la pantalla y lleva a las viñetas de la mañana.'''

    FLOOR_KEYS : dict[str, str] = {"piso1": "llave_tigre", "piso2": "llave_cofre"}

    progression : Progression
    death_policy : DeathPolicy

    def __init__(self, progression : Progression, death_policy : DeathPolicy) -> None:
        self.progression = progression
        self.death_policy = death_policy

    @property
    @override
    def first_level(self) -> str:
        return self.progression.first

    @override
    def begin(self, flow : GameFlow) -> None:
        flow.play_intro(lambda: flow.advance_to(self.first_level))

    @override
    def prepare(self, level : Level, flow : GameFlow) -> None:
        if Config.TUTORIAL_ENABLED and not flow.session.tutorial_done and isinstance(level, TutorialHost):
            TutorialSystem.attach(level, flow)
        if not Config.TUTORIAL_SIGNS and hasattr(level, "gate_tutorial"):
            level.world.foreground.layers.append(level.gate_tutorial)
        if Config.TUTORIAL_SIGNS and isinstance(level, TeachesControls):
            level.world.foreground.layers.append(level.tutorial)
        StoryCombatHints.attach(level, flow)
        if key_id := self.FLOOR_KEYS.get(flow.session.level):
            level.encounter.require_key(key_id)

    @override
    def on_level_completed(self, flow : GameFlow) -> None:
        following = self.progression.next_after(flow.session.level)
        if following is None:       # el último piso: desde la luz de la luna, su interludio y la mañana
            if flow.session.level in VignetteScene.INTERLUDES:
                flow.play_interlude(flow.session.level, flow.play_morning, from_light=True)
            else:
                flow.play_ending()
            return
        flow.play_interlude(flow.session.level, lambda: flow.advance_to(following))

    @override
    def on_player_died(self, flow : GameFlow) -> None:
        self.death_policy.on_player_died(flow)

    @override
    def on_abandon(self, flow : GameFlow) -> None:
        flow.main_menu()


class ChallengeMode(GameMode):
    '''El modo desafío: una pelea suelta contra un jefe, con estadísticas.

    Cada nivel que se arma lleva un ``FightRecorder`` nuevo. Ganar o morir termina el intento: se guarda
    en ``records`` y se pasa a la pantalla de resultados. Si el jugador muere cuando el jefe ya cayó
    (mientras se deshace), cuenta como victoria. Abandonar vuelve a la selección sin guardar nada.
    '''

    challenge : Challenge
    records : ChallengeRecords
    recorder : FightRecorder | None

    def __init__(self, challenge : Challenge, records : ChallengeRecords) -> None:
        self.challenge = challenge
        self.records = records
        self.recorder = None

    @property
    @override
    def first_level(self) -> str:
        return self.challenge.level

    @override
    def prepare(self, level : Level, flow : GameFlow) -> None:
        self.recorder = FightRecorder(self.challenge.id, level.player, level.events)
        level.world.add_system(self.recorder)

    @override
    def on_level_completed(self, flow : GameFlow) -> None:
        self._finish(flow, victory=True)

    @override
    def on_player_died(self, flow : GameFlow) -> None:
        self._finish(flow, victory=self.recorder is not None and self.recorder.boss_defeated)

    @override
    def on_abandon(self, flow : GameFlow) -> None:
        flow.challenge_select()

    def _finish(self, flow : GameFlow, victory : bool) -> None:
        recorder = self.recorder
        if recorder is None or recorder.result is not None:
            return                          # ya terminó (ganar y morir en el mismo paso)
        stats = recorder.finish(victory)
        update = self.records.add(stats)
        flow.show_result(self.challenge, stats, update)
