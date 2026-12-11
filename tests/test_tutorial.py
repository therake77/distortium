'''El tutorial del piso 1: el atril de práctica, la cadena de pasos, el cartel con las teclas, y su
instalación (solo en la historia, una vez por partida, saltable con Esc mantenido).'''
import pygame
import pytest
from pygame import Vector2

from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult, Team
from distortium.input.input_state import InputState
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.tutorial.practice_dummy import PracticeDummy
from distortium.scenes.game_session import GameSession
from distortium.shared.config import Config

DT = Config.FIXED_DT


class Keys:
    def __init__(self) -> None:
        self.down = set()

    def __getitem__(self, key) -> bool:
        return key in self.down


@pytest.fixture
def level(assets):
    keys = Keys()
    inp = InputState(source=lambda: keys)
    inp.keys = keys
    return FloorOneLevel(assets, inp, GameSession("piso1"))


def run(world, seconds : float) -> None:
    for _ in range(round(seconds / DT)):
        world.update(DT)


def make_dummy(level) -> PracticeDummy:
    spot = level.tutorial_stand
    dummy = PracticeDummy(level.world.vfx.assets, spot, level.player)
    level.world.add(dummy)
    return dummy


class TestPracticeDummy:
    def test_is_an_enemy_that_can_be_hit(self, level):
        dummy = make_dummy(level)
        assert dummy.team is Team.ENEMY
        assert dummy.hurtbox is not None

    def test_never_dies(self, level):
        dummy = make_dummy(level)
        for _ in range(500):
            result = dummy.receive_hit(Attack(damage=9))
        assert dummy.alive
        assert result is HitResult.DAMAGED

    def test_ignores_attacks_without_damage(self, level):
        dummy = make_dummy(level)
        heard = []
        dummy.subscribe(heard.append)
        assert dummy.receive_hit(Attack(damage=0)) is HitResult.IGNORED
        assert heard == []

    def test_reports_each_hit_to_listeners(self, level):
        dummy = make_dummy(level)
        heard = []
        dummy.subscribe(heard.append)
        dummy.receive_hit(Attack(damage=1))
        dummy.receive_hit(Attack(damage=1))
        assert len(heard) == 2

    def test_reacts_visually_to_a_hit(self, level):
        dummy = make_dummy(level)
        assert dummy.wobble == 0.0
        dummy.receive_hit(Attack(damage=1))
        assert dummy.wobble > 0.0
        run(level.world, 2.0)
        assert dummy.wobble == 0.0

    def test_stays_quiet_until_asked_to_pulse(self, level):
        dummy = make_dummy(level)
        level.player.position = Vector2(dummy.center.x - 200, dummy.position.y)
        run(level.world, Config.TUTORIAL_PULSE_PERIOD * 2)
        assert not [e for e in level.world.entities if isinstance(e, WhisperWave)]

    def test_pulses_slowly_once_asked(self, level):
        dummy = make_dummy(level)
        level.player.position = Vector2(dummy.center.x - 200, dummy.position.y)
        dummy.start_pulsing()
        run(level.world, Config.TUTORIAL_PULSE_DELAY + 0.1)
        pulses = [e for e in level.world.entities if isinstance(e, WhisperWave)]
        assert len(pulses) == 1
        assert pulses[0].team is Team.ENEMY
        run(level.world, Config.TUTORIAL_PULSE_PERIOD)
        assert len([e for e in level.world.entities if isinstance(e, WhisperWave)]) >= 1

    def test_does_not_pulse_when_the_player_is_far(self, level):
        dummy = make_dummy(level)
        level.player.position = Vector2(dummy.center.x - Config.TUTORIAL_PULSE_RANGE - 300, dummy.position.y)
        dummy.start_pulsing()
        run(level.world, Config.TUTORIAL_PULSE_PERIOD)
        assert not [e for e in level.world.entities if isinstance(e, WhisperWave)]

    def test_stand_is_inside_the_tutorial_stretch(self, level):
        spot = level.tutorial_stand
        assert 0 < spot.x < Config.TUTORIAL_LENGTH
        assert spot.x > FloorOneLevel.SPAWN[0] + Config.TUTORIAL_MOVE_DISTANCE
