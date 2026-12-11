'''El tutorial del piso 1: el atril de práctica, la cadena de pasos, el cartel con las teclas, y su
instalación (solo en la historia, una vez por partida, saltable con Esc mantenido).'''
import pygame
import pytest
from pygame import Vector2

from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult, Team
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.input.key_bindings import KeyBindings
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.tutorial.practice_dummy import PracticeDummy
from distortium.levels.tutorial.tutorial_signal import TutorialSignal
from distortium.levels.tutorial.tutorial_step import TutorialSteps
from distortium.render.renderer_factory import RendererFactory
from distortium.render.text import TextCache
from distortium.scenes.game_session import GameSession
from distortium.shared.config import Config
from distortium.ui.tutorial_prompt import TutorialPrompt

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


class TestTutorialSteps:
    def test_chain_follows_the_planned_order(self):
        signals = [step.signal for step in TutorialSteps.default()]
        assert signals == [
            TutorialSignal.MOVED, TutorialSignal.JUMPED, TutorialSignal.STRUCK, TutorialSignal.THROWN,
            TutorialSignal.PARRIED, TutorialSignal.DASHED, TutorialSignal.WAVED, TutorialSignal.CHORDED,
        ]

    def test_each_step_shows_its_actions(self):
        by_signal = {step.signal: step.actions for step in TutorialSteps.default()}
        assert by_signal[TutorialSignal.MOVED] == (Action.LEFT, Action.RIGHT)
        assert by_signal[TutorialSignal.JUMPED] == (Action.JUMP,)
        assert by_signal[TutorialSignal.THROWN] == (Action.THROW,)
        assert by_signal[TutorialSignal.PARRIED] == (Action.PARRY,)
        assert by_signal[TutorialSignal.DASHED] == (Action.DASH,)
        assert by_signal[TutorialSignal.CHORDED] == (Action.CHORD,)

    def test_only_the_parry_step_provokes_the_dummy(self):
        assert [step.signal for step in TutorialSteps.default() if step.provoke] == [TutorialSignal.PARRIED]

    def test_only_the_final_notice_dismisses_itself(self):
        timed = [step for step in TutorialSteps.default() if step.timeout is not None]
        assert [step.signal for step in timed] == [TutorialSignal.CHORDED]
        assert timed[0].timeout == Config.TUTORIAL_NOTICE_TIME


class TestTutorialPrompt:
    @pytest.fixture
    def bindings(self):
        return KeyBindings.default()

    @pytest.fixture
    def prompt(self, assets, bindings):
        return TutorialPrompt(assets, TextCache(), bindings)

    def test_keycaps_come_from_the_bindings(self, prompt, bindings):
        assert [cap.label for cap in prompt.caps(Action.THROW)] == ["F"]
        bindings.rebind(Action.THROW, (pygame.K_g,))
        assert [cap.label for cap in prompt.caps(Action.THROW)] == ["G"]

    def test_actions_with_a_mouse_button_also_show_its_icon(self, prompt):
        caps = prompt.caps(Action.ATTACK)
        assert [cap.label for cap in caps] == ["X", None]
        assert [cap.button for cap in caps] == [None, Config.MOUSE_LEFT]
        assert [cap.button for cap in prompt.caps(Action.PARRY)] == [None, Config.MOUSE_RIGHT]
        assert [cap.button for cap in prompt.caps(Action.CHORD)] == [None, Config.MOUSE_MIDDLE]

    def test_remapping_the_mouse_changes_the_icon(self, prompt, bindings):
        bindings.rebind_mouse(Action.ATTACK, (Config.MOUSE_RIGHT,))
        assert prompt.caps(Action.ATTACK)[-1].button == Config.MOUSE_RIGHT

    def test_long_key_names_are_shortened(self, prompt):
        assert [cap.label for cap in prompt.caps(Action.DASH)] == ["SHIFT"]
        assert [cap.label for cap in prompt.caps(Action.JUMP)] == ["ESPACIO"]

    def test_skip_hint_names_the_back_key(self, prompt, bindings):
        assert "ESC" in prompt.hint
        bindings.rebind(Action.BACK, (pygame.K_p,))
        assert "P" in prompt.hint

    def test_draws_only_while_a_step_is_shown(self, prompt):
        renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "test")
        try:
            def painted() -> bool:
                renderer.begin_frame((0, 0, 0))
                prompt.draw(renderer, Vector2(0, 0))
                shot = renderer.screenshot()
                return any(shot.get_at((x, y))[:3] != (0, 0, 0) for x in range(0, shot.get_width(), 7) for y in range(0, 200, 5))
            assert not painted()
            prompt.show(TutorialSteps.default()[0])
            for _ in range(60):
                prompt.update(DT)
            assert painted()
            prompt.clear()
            for _ in range(60):
                prompt.update(DT)
            assert not painted()
        finally:
            renderer.close()
