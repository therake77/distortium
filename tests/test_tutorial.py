'''El tutorial del piso 1: el atril de práctica, la cadena de pasos, el cartel con las teclas, y su
instalación (solo en la historia, una vez por partida, saltable con Esc mantenido).'''
import pygame
import pytest
from pygame import Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.challenges.challenge import Challenge
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult, Team
from distortium.entities.movement_event import MovementEvent
from distortium.entities.parry import ParryEvent
from distortium.entities.sound_wave import WaveTier
from distortium.entities.wave_charge import WaveFired
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.input.key_bindings import KeyBindings
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.tutorial.practice_dummy import PracticeDummy
from distortium.levels.tutorial.tutorial_signal import TutorialSignal
from distortium.levels.tutorial.tutorial_step import TutorialSteps
from distortium.levels.tutorial.tutorial_system import TutorialSystem
from distortium.render.renderer_factory import RendererFactory
from distortium.render.text import TextCache
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.game_session import GameSession
from distortium.scenes.progression import Progression
from distortium.shared.config import Config
from distortium.tutorial.tutorial_layer import TeachesControls, TutorialLayer
from distortium.tutorial.tutorial_script import TutorialScript
from distortium.ui.tutorial_prompt import TutorialPrompt
from distortium.ui.ui_skin import UiSkin

DT = Config.FIXED_DT


class Keys:
    def __init__(self) -> None:
        self.down = set()

    def __getitem__(self, key) -> bool:
        return key in self.down


@pytest.fixture
def session() -> GameSession:
    return GameSession("piso1")


@pytest.fixture
def level(assets, session):
    keys = Keys()
    inp = InputState(source=lambda: keys)
    inp.keys = keys
    return FloorOneLevel(assets, inp, session)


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


class FakeFlow:
    def __init__(self, assets, inp, session) -> None:
        self.assets = assets
        self.input = inp
        self.session = session
        self.text = TextCache()
        self.paused = 0

    def pause_now(self) -> None:
        self.paused += 1


@pytest.fixture
def flow(assets, level, session):
    return FakeFlow(assets, level.player.controller.input, session)


@pytest.fixture
def tutorial(level, flow, sounds):
    return TutorialSystem.attach(level, flow, sounds)


def tick(level, flow, seconds : float) -> None:
    for _ in range(round(seconds / DT)):
        flow.input.update()
        level.world.update(DT)


def settle(tutorial, level, flow, limit : float = 3.0) -> float:
    '''Pasos hasta que termina la espera del paso completado (la cámara lenta del parry la alarga).'''
    elapsed = 0.0
    tick(level, flow, DT)
    elapsed += DT
    while tutorial.wait.active and elapsed < limit:
        tick(level, flow, DT)
        elapsed += DT
    return elapsed


def emit(level, tutorial, signal : TutorialSignal) -> None:
    controller = level.player.controller
    match signal:
        case TutorialSignal.MOVED:
            level.player.position.x += Config.TUTORIAL_MOVE_DISTANCE + 8
        case TutorialSignal.JUMPED:
            controller._emit(MovementEvent.JUMPED)
        case TutorialSignal.STRUCK:
            tutorial.dummy.receive_hit(Attack(damage=1))
        case TutorialSignal.THROWN:
            controller._emit(MovementEvent.THROWN)
        case TutorialSignal.PARRIED:
            controller.parry._emit(ParryEvent.SUCCEEDED)
        case TutorialSignal.DASHED:
            controller._emit(MovementEvent.DASHED)
        case TutorialSignal.WAVED:
            for listener in controller.charge.listeners:
                listener(WaveFired(WaveTier.all()[0], Vector2(0, 0), False))
        case TutorialSignal.CHORDED:
            level.player.controller.input.keys.down.add(pygame.K_e)


class TestTutorialSystem:
    def test_starts_on_the_first_step(self, tutorial):
        assert tutorial.prompt.step == TutorialSteps.default()[0]
        assert tutorial.session.tutorial is tutorial

    def test_prompt_and_dummy_live_in_the_world(self, tutorial, level):
        assert tutorial.dummy in level.world.entities
        assert tutorial.prompt in level.world.hud.layers
        assert tutorial in level.world.systems

    def test_a_done_step_plays_the_cue_then_waits_before_the_next(self, tutorial, level, flow, sounds):
        emit(level, tutorial, TutorialSignal.MOVED)
        tick(level, flow, DT * 2)
        assert sounds.played == [SoundCue.TUTORIAL_OK]
        assert tutorial.prompt.done
        assert tutorial.prompt.step == TutorialSteps.default()[0]
        settle(tutorial, level, flow)
        assert tutorial.prompt.step == TutorialSteps.default()[1]
        assert not tutorial.prompt.done

    def test_signals_of_other_steps_are_ignored(self, tutorial, level, flow, sounds):
        for signal in (TutorialSignal.THROWN, TutorialSignal.DASHED, TutorialSignal.JUMPED, TutorialSignal.PARRIED):
            emit(level, tutorial, signal)
        tick(level, flow, 1.0)
        assert tutorial.prompt.step == TutorialSteps.default()[0]
        assert sounds.played == []

    def test_signals_during_the_pause_do_not_count(self, tutorial, level, flow):
        emit(level, tutorial, TutorialSignal.MOVED)
        tick(level, flow, DT * 2)
        emit(level, tutorial, TutorialSignal.JUMPED)
        settle(tutorial, level, flow)
        assert tutorial.prompt.step == TutorialSteps.default()[1]
        tick(level, flow, 0.5)
        assert tutorial.prompt.step == TutorialSteps.default()[1]

    def test_walking_less_than_the_distance_does_not_count(self, tutorial, level, flow):
        level.player.position.x += Config.TUTORIAL_MOVE_DISTANCE - 20
        tick(level, flow, 0.3)
        assert tutorial.prompt.step == TutorialSteps.default()[0] and not tutorial.prompt.done

    def test_the_dummy_pulses_only_during_the_parry_step(self, tutorial, level, flow):
        steps = TutorialSteps.default()
        for step in steps[:4]:
            assert not tutorial.dummy.pulsing
            emit(level, tutorial, step.signal)
            settle(tutorial, level, flow)
        assert tutorial.prompt.step == steps[4] and tutorial.dummy.pulsing
        emit(level, tutorial, TutorialSignal.PARRIED)
        settle(tutorial, level, flow)
        assert tutorial.prompt.step == steps[5] and not tutorial.dummy.pulsing

    def test_the_whole_chain_fits_in_the_budget(self, tutorial, level, flow, sounds):
        elapsed = 0.0
        for step in TutorialSteps.default():
            assert tutorial.prompt.step == step
            emit(level, tutorial, step.signal)
            elapsed += settle(tutorial, level, flow)
        assert tutorial.finished
        assert sounds.played == [SoundCue.TUTORIAL_OK] * len(TutorialSteps.default())
        assert elapsed <= Config.TUTORIAL_BUDGET

    def test_the_worst_case_chain_fits_in_the_budget(self):
        steps = TutorialSteps.default()
        pauses = Config.TUTORIAL_STEP_PAUSE * len(steps)
        notice = sum(step.timeout or 0.0 for step in steps)
        assert pauses + notice <= Config.TUTORIAL_BUDGET / 2

    def test_finishing_cleans_up_and_marks_the_session(self, tutorial, level, flow):
        for step in TutorialSteps.default():
            emit(level, tutorial, step.signal)
            settle(tutorial, level, flow)
        tick(level, flow, DT * 4)
        assert tutorial.session.tutorial_done
        assert tutorial.session.tutorial is None
        assert not tutorial.prompt.visible
        assert not tutorial.dummy.alive
        assert tutorial not in level.world.systems

    def test_the_final_notice_dismisses_itself(self, tutorial, level, flow):
        for step in TutorialSteps.default()[:-1]:
            emit(level, tutorial, step.signal)
            settle(tutorial, level, flow)
        tick(level, flow, DT * 2)
        assert tutorial.prompt.step == TutorialSteps.default()[-1]
        tick(level, flow, Config.TUTORIAL_NOTICE_TIME - 0.5)
        assert not tutorial.finished
        tick(level, flow, 1.0)
        assert tutorial.finished and tutorial.session.tutorial_done

    def test_walking_past_the_stretch_ends_it(self, tutorial, level, flow):
        level.player.position.x = Config.TUTORIAL_LENGTH + 10
        tick(level, flow, 0.1)
        assert tutorial.finished and tutorial.session.tutorial_done


class TestSkippingWithBack:
    def press_back(self, tutorial, level, flow) -> bool:
        flow.input.keys.down.add(pygame.K_ESCAPE)
        flow.input.update()
        assert flow.input.was_pressed(Action.BACK)
        return tutorial.intercept_back()

    def test_holding_back_skips_it(self, tutorial, level, flow):
        assert self.press_back(tutorial, level, flow)
        tick(level, flow, Config.TUTORIAL_SKIP_HOLD / 2)
        assert not tutorial.finished and 0.3 < tutorial.prompt.skip_progress < 0.7
        tick(level, flow, Config.TUTORIAL_SKIP_HOLD / 2 + 0.1)
        assert tutorial.finished and tutorial.session.tutorial_done
        assert flow.paused == 0

    def test_releasing_the_key_after_the_skip_does_not_pause(self, tutorial, level, flow):
        self.press_back(tutorial, level, flow)
        tick(level, flow, Config.TUTORIAL_SKIP_HOLD + 0.1)
        flow.input.keys.down.discard(pygame.K_ESCAPE)
        tick(level, flow, 0.2)
        assert flow.paused == 0

    def test_a_short_tap_still_opens_the_pause(self, tutorial, level, flow):
        self.press_back(tutorial, level, flow)
        tick(level, flow, 0.15)
        assert flow.paused == 0
        flow.input.keys.down.discard(pygame.K_ESCAPE)
        tick(level, flow, 0.1)
        assert flow.paused == 1
        assert not tutorial.finished
        assert tutorial.prompt.skip_progress == 0.0

    def test_back_held_without_a_fresh_press_is_not_a_skip(self, tutorial, level, flow):
        flow.input.keys.down.add(pygame.K_ESCAPE)
        tick(level, flow, Config.TUTORIAL_SKIP_HOLD * 2)
        assert not tutorial.finished and flow.paused == 0

    def test_once_finished_back_is_left_to_the_pause(self, tutorial, level, flow):
        level.player.position.x = Config.TUTORIAL_LENGTH + 10
        tick(level, flow, 0.1)
        assert not tutorial.intercept_back()


def story(flow) -> StoryMode:
    return StoryMode(Progression(Config.LEVEL_ORDER), GameOverPolicy())


class TestActivation:
    def test_story_mode_installs_it_on_the_first_floor(self, level, flow):
        story(flow).prepare(level, flow)
        assert [s for s in level.world.systems if isinstance(s, TutorialSystem)]
        assert flow.session.tutorial is not None

    def test_it_does_not_repeat_once_done(self, assets, level, flow):
        mode = story(flow)
        mode.prepare(level, flow)
        flow.session.tutorial.finish()
        retried = FloorOneLevel(assets, level.player.controller.input, flow.session)
        mode.prepare(retried, flow)
        assert not [s for s in retried.world.systems if isinstance(s, TutorialSystem)]
        assert flow.session.tutorial is None

    def test_challenge_mode_never_installs_it(self, level, flow):
        ChallengeMode(Challenge("tigre", "Tigre", "jefe1"), records=None).prepare(level, flow)
        assert not [s for s in level.world.systems if isinstance(s, TutorialSystem)]
        assert flow.session.tutorial is None

    def test_the_config_switch_turns_it_off(self, level, flow, monkeypatch):
        monkeypatch.setattr(Config, "TUTORIAL_ENABLED", False)
        story(flow).prepare(level, flow)
        assert not [s for s in level.world.systems if isinstance(s, TutorialSystem)]

    def test_levels_without_a_stand_do_not_get_it(self, assets, flow):
        arena = BossOneArenaLevel(assets, flow.input, flow.session)
        story(flow).prepare(arena, flow)
        assert not [s for s in arena.world.systems if isinstance(s, TutorialSystem)]


class Walker:
    '''Lo único que el tutorial lee del profesor: dónde está.'''

    def __init__(self, x : float) -> None:
        self.center = Vector2(x, 500)


class Recorder:
    size = Vector2(1280, 720)

    def __init__(self) -> None:
        self.images = []
        self.rects = []

    def draw(self, image, position, **kwargs) -> None:
        self.images.append((image, Vector2(position), kwargs))

    def fill_rect(self, rect, color) -> None:
        self.rects.append((rect, color))


def test_the_script_covers_every_mechanic_before_the_arena():
    signs = TutorialScript.floor_one()
    titles = [sign.title for sign in signs]
    assert titles == ["Caminar", "El arma", "La onda", "Dash", "Rebatir", "Armonía"]
    xs = [sign.x for sign in signs]
    assert xs == sorted(xs) and xs[-1] < len(FloorOneLevel.GRID[0]) * FloorOneLevel.TILE_SIZE
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    assert min(gaps) < TutorialLayer.LINGER + TutorialLayer.REACH


def test_one_sign_at_a_time(assets):
    signs = TutorialScript.floor_one()
    walker = Walker(0)
    layer = TutorialLayer(signs, walker, UiSkin.shared(assets), TextCache.from_config())
    assert layer.active is None
    for x in range(0, 3200, 10):
        walker.center.x = x
        layer.update(0.05)
        assert sum(1 for v in layer.visibility if v > 0) <= 2
    walker.center.x = signs[-1].x + TutorialLayer.LINGER + 1
    assert layer.active is None


def test_signs_fade_in_near_and_out_far(assets):
    signs = TutorialScript.floor_one()
    walker = Walker(signs[0].x)
    layer = TutorialLayer(signs, walker, UiSkin.shared(assets), TextCache.from_config())
    layer.update(TutorialLayer.FADE_TIME / 2)
    assert 0 < layer.visibility[0] < 1 and layer.visibility[1:] == [0.0] * (len(signs) - 1)
    layer.update(TutorialLayer.FADE_TIME)
    assert layer.visibility[0] == 1.0
    recorder = Recorder()
    layer.draw(recorder, Vector2(0, 0))
    assert recorder.rects and recorder.images
    walker.center.x = signs[1].x - TutorialLayer.REACH
    layer.update(2 * TutorialLayer.FADE_TIME)
    assert layer.visibility[0] == 0.0 and layer.visibility[1] == 1.0
    width, height = layer.size(signs[1])
    assert width > 200 and height > 80


def test_floor_one_prepares_tutorial_signs_without_showing_them(assets):
    level = FloorOneLevel(assets, InputState(source=lambda: [False] * 512))
    assert level.tutorial not in level.world.foreground.layers
