from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from pygame import Surface, Vector2

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.audio.tone_synth import ToneSynth
from distortium.entities.health import Health
from distortium.game import Game
from distortium.input.input_state import InputState
from distortium.render.renderer_factory import RendererFactory
from distortium.scenes.death_policy import RetryLevel
from distortium.scenes.ending_scene import EndingScene
from distortium.scenes.game_flow import GameFlow
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.game_session import GameSession
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.scene import Scene
from distortium.scenes.scene_manager import SceneManager
from distortium.scenes.title_scene import TitleScene
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.hud import Hud
from distortium.ui.hud_sprites import HudSprites
from distortium.vfx.vfx_library import VfxLibrary


@pytest.fixture
def dummy_pygame(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    try:
        yield
    finally:
        pygame.quit()


def _make_hud_sprites() -> HudSprites:
    pip_full = Surface((18, 18), pygame.SRCALPHA)
    pip_full.fill((232, 226, 214, 255))
    pip_empty = Surface((18, 18), pygame.SRCALPHA)
    pip_empty.fill((60, 56, 64, 255))
    boss_frame = Surface((566, 14), pygame.SRCALPHA)
    boss_frame.fill((30, 26, 34, 255))
    boss_fill = Surface((560, 8), pygame.SRCALPHA)
    boss_fill.fill((255, 255, 255, 255))
    boss_marker = Surface((2, 18), pygame.SRCALPHA)
    boss_marker.fill((255, 255, 255, 255))
    return HudSprites(pip_full, pip_empty, boss_frame, boss_fill, boss_marker)


def _make_flow(tmp_path: Path) -> GameFlow:
    scenes = SceneManager()
    assets = AssetManager(Config.ASSETS_DIR)
    input_state = InputState(source=lambda: [False] * 512, mouse_source=lambda: (False, False, False))
    viewport = Vector2(Config.W_WIDTH, Config.W_HEIGHT)
    session = GameSession(Config.START_LEVEL)
    progression = Progression(Config.LEVEL_ORDER)
    return GameFlow(scenes, assets, input_state, viewport, session, progression, RetryLevel())


def _advance_transition(flow: GameFlow, max_steps: int = 400) -> None:
    for _ in range(max_steps):
        flow.scenes.update(Config.FIXED_DT)
        if not flow.scenes.transitioning:
            return
    raise AssertionError("La transición no terminó a tiempo")


def _lit_bounds_x(surface: Surface, y_min: int, y_max: int) -> tuple[int, int]:
    xs: list[int] = []
    for y in range(y_min, min(y_max, surface.get_height())):
        for x in range(surface.get_width()):
            if surface.get_at((x, y))[:3] != (0, 0, 0):
                xs.append(x)
    assert xs
    return min(xs), max(xs)


def test_renderer_draw_text_alignment_and_lru_cache(dummy_pygame: None) -> None:
    renderer = RendererFactory.create("pygame", 400, 240, "text-test")
    try:
        renderer.begin_frame((0, 0, 0))
        renderer.draw_text("DISTORTIUM", Vector2(200, 20), size=24, color=(232, 226, 214), align="left")
        renderer.draw_text("DISTORTIUM", Vector2(200, 70), size=24, color=(232, 226, 214), align="center")
        renderer.draw_text("DISTORTIUM", Vector2(200, 120), size=24, color=(232, 226, 214), align="right")
        renderer.draw_text("", Vector2(200, 160), size=24, color=(232, 226, 214))
        renderer.draw_text("OCULTO", Vector2(200, 180), size=24, color=(232, 226, 214), alpha=0)
        renderer.end_frame()

        shot = renderer.screenshot()
        left_min, left_max = _lit_bounds_x(shot, 15, 50)
        center_min, center_max = _lit_bounds_x(shot, 65, 100)
        right_min, right_max = _lit_bounds_x(shot, 115, 150)

        assert left_min >= 200
        assert center_min < 200 < center_max
        assert right_min < right_max <= 200
        assert left_max > center_max > right_max

        renderer.draw_text("DISTORTIUM", Vector2(10, 10), size=24, color=(232, 226, 214))
        assert renderer.text_cache_size >= 1

        limit = renderer.TEXT_CACHE_LIMIT
        for index in range(limit + 25):
            renderer.draw_text(f"item-{index}", Vector2(10, 10), size=16, color=(200, 200, 200))
        assert renderer.text_cache_size == limit

        with pytest.raises(ValueError):
            renderer.draw_text("bad", Vector2(0, 0), align="justify")
    finally:
        renderer.close()


def test_sound_bank_tuning_preload_play_and_disabled_noop(dummy_pygame: None, monkeypatch: pytest.MonkeyPatch) -> None:
    synth = ToneSynth(volume=0.2)
    bank = SoundBank(synth)
    expected_world_a = Config.TONE_BASE * (2 ** (-50 / 1200))
    assert bank.world_frequency(0) == pytest.approx(expected_world_a, rel=1e-6)
    assert bank.tuned_frequency(0) == pytest.approx(Config.TONE_BASE, rel=1e-6)

    bank.preload()
    for cue in SoundCue:
        assert bank.play(cue) is True
    bank.play_note(0, 4, 7)
    bank.play_world_note(0, 3)

    monkeypatch.setattr(Config, "AUDIO_ENABLED", False)
    disabled_synth = ToneSynth(volume=0.2)
    disabled_bank = SoundBank(disabled_synth)
    assert disabled_bank.enabled is False
    disabled_bank.preload()
    for cue in SoundCue:
        assert disabled_bank.play(cue) is False


class _FullBossMock:
    boss_fraction: float = 0.45
    phase: str = "susurros"
    boss_name: str = "El Tigre y los Tres que Susurran"
    boss_proverb: str = "三人成虎"
    regen_fraction: float = 0.35


class _MinimalBossMock:
    boss_fraction: float = 0.75
    phase: str = "tigre"


class _ResonanceMock:
    def __init__(self, chain: int, tuned: bool, wave_charge: float) -> None:
        self.chain = chain
        self.tuned = tuned
        self.wave_charge = wave_charge


def test_hud_renders_health_boss_resonance_and_wave_charge(dummy_pygame: None) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "hud-test")
    try:
        health = Health(5)
        health.damage(2)
        sprites = _make_hud_sprites()
        resonance = _ResonanceMock(chain=3, tuned=True, wave_charge=0.8)
        hud = Hud(health, sprites, boss=_FullBossMock(), threshold=0.5, resonance=resonance)

        renderer.begin_frame((10, 10, 14))
        hud.update(Config.FIXED_DT)
        hud.draw(renderer, Vector2(40, 25))
        renderer.end_frame()

        shot = renderer.screenshot()
        top_left_lit = any(shot.get_at((x, y))[:3] != (10, 10, 14) for x in range(20, 140) for y in range(20, 45))
        boss_area_lit = any(shot.get_at((x, y))[:3] != (10, 10, 14) for x in range(400, 880) for y in range(640, 705))
        assert top_left_lit
        assert boss_area_lit

        minimal_hud = Hud(health, sprites, boss=_MinimalBossMock(), wave_charge=0.5)
        renderer.begin_frame((10, 10, 14))
        minimal_hud.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
    finally:
        renderer.close()


def test_title_scene_navigation_and_actions(dummy_pygame: None, tmp_path: Path) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "title-test")
    try:
        flow = _make_flow(tmp_path)
        flow.start_title()
        scene = flow.scenes.current
        assert isinstance(scene, TitleScene)

        scene.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        scene.draw(renderer)
        renderer.end_frame()

        assert scene.selected_index == 0
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        assert scene.selected_index == 1
        scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP))
        assert scene.selected_index == 0

        play_center = scene.option_rects[0].center
        scene.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=play_center))
        assert flow.scenes.transitioning
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, VignetteScene)

        flow2 = _make_flow(tmp_path)
        flow2.start_title()
        title2 = flow2.scenes.current
        assert isinstance(title2, TitleScene)
        title2.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        assert flow2.quit_requested is True
    finally:
        renderer.close()


class _MarkerScene(Scene):
    drawn: bool = False

    def update(self, dt: float) -> None:
        pass

    def draw(self, renderer) -> None:
        self.drawn = True
        renderer.fill_rect(pygame.Rect(0, 0, 50, 50), (120, 40, 40))


def test_pause_scene_overlay_and_actions(dummy_pygame: None, tmp_path: Path) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "pause-test")
    try:
        flow = _make_flow(tmp_path)
        marker = _MarkerScene()
        pause = PauseScene(flow, underlying=marker)
        assert pause.OPAQUE is False

        pause.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        pause.draw(renderer)
        renderer.end_frame()
        assert marker.drawn is True

        flow.start(Config.START_LEVEL)
        assert isinstance(flow.scenes.current, GameplayScene)
        flow.scenes.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        assert isinstance(flow.scenes.current, PauseScene)

        flow.scenes.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        assert isinstance(flow.scenes.current, GameplayScene)

        flow.pause()
        pause_scene = flow.scenes.current
        assert isinstance(pause_scene, PauseScene)
        pause_scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        pause_scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        pause_scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, TitleScene)
    finally:
        renderer.close()


def test_vignette_scene_intro_and_ending_frames(dummy_pygame: None, tmp_path: Path) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "vignette-test")
    try:
        flow = _make_flow(tmp_path)
        intro = VignetteScene.intro(flow)
        assert len(intro.frames) == 6
        assert "23:40" in intro.frames[0].line
        assert "440" in intro.frames[5].line

        for expected_idx in range(6):
            assert intro.index == expected_idx
            intro.update(0.1)
            renderer.begin_frame((0, 0, 0))
            intro.draw(renderer)
            renderer.end_frame()
            intro.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))

        _advance_transition(flow)
        assert isinstance(flow.scenes.current, GameplayScene)

        ending = VignetteScene.ending(flow)
        assert len(ending.frames) == 2
        assert "23:41" in ending.frames[0].line
        ending.update(0.1)
        renderer.begin_frame((0, 0, 0))
        ending.draw(renderer)
        renderer.end_frame()
        ending.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, TitleScene)
    finally:
        renderer.close()


def test_ending_scene_and_game_over_scene(dummy_pygame: None, tmp_path: Path) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "ending-gameover-test")
    try:
        flow = _make_flow(tmp_path)
        flow.start_ending()
        _advance_transition(flow)
        ending = flow.scenes.current
        assert isinstance(ending, EndingScene)
        ending.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        ending.draw(renderer)
        renderer.end_frame()
        ending.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(100, 100)))
        _advance_transition(flow)
        vignettes = flow.scenes.current
        assert isinstance(vignettes, VignetteScene)
        assert len(vignettes.frames) == 2

        flow.open_game_over()
        _advance_transition(flow)
        game_over = flow.scenes.current
        assert isinstance(game_over, GameOverScene)
        game_over.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        game_over.draw(renderer)
        renderer.end_frame()
        game_over.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, GameplayScene)
    finally:
        renderer.close()


def test_game_flow_full_lifecycle(dummy_pygame: None, tmp_path: Path) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "flow-test")
    try:
        flow = _make_flow(tmp_path)

        flow.start_title()
        assert isinstance(flow.scenes.current, TitleScene)

        flow.start_intro()
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, VignetteScene)

        flow.scenes.current.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, GameplayScene)

        flow.pause()
        assert isinstance(flow.scenes.current, PauseScene)

        flow.resume()
        assert isinstance(flow.scenes.current, GameplayScene)

        flow.open_game_over()
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, GameOverScene)

        flow.start_ending()
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, EndingScene)

        flow.return_to_title()
        _advance_transition(flow)
        assert isinstance(flow.scenes.current, TitleScene)
    finally:
        renderer.close()


def test_game_escape_opens_pause_instead_of_quitting(dummy_pygame: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Config, "START_IN_MENU", False)
    game = Game()
    game.running = True
    try:
        assert isinstance(game.scenes.current, GameplayScene)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        game.handle_events()
        assert game.running is True
        assert isinstance(game.scenes.current, PauseScene)

        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        game.handle_events()
        assert game.running is True
        assert isinstance(game.scenes.current, GameplayScene)
    finally:
        game.renderer.close()


class _CombatMock:
    harmony_fraction = 1.0
    dodge_ready = True
    hurt_flash = 1.0


def test_hud_low_health_pips_pulse_and_combat_widgets_draw(dummy_pygame: None) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "hud-low-health")
    try:
        health = Health(Config.PLAYER_MAX_HEALTH)
        hud = Hud(health, _make_hud_sprites(), combat=_CombatMock())
        assert hud.pip_pulse == 0.0
        health.damage(Config.PLAYER_MAX_HEALTH - Config.LOW_HEALTH_THRESHOLD)
        hud.update(0.15)
        assert hud.low_health
        samples = set()
        for _ in range(4):
            hud.update(0.1)
            samples.add(round(hud.pip_pulse, 2))
        assert len(samples) > 1
        renderer.begin_frame((10, 10, 14))
        hud.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
        shot = renderer.screenshot()
        assert shot.get_at((5, 5))[:3] != (10, 10, 14)
    finally:
        renderer.close()


def test_player_damage_triggers_flash_hit_stop_shake_and_sound(dummy_pygame: None, monkeypatch: pytest.MonkeyPatch) -> None:
    from distortium.entities.hurt_feedback import HurtFeedback
    from distortium.world.background.base import Background
    from distortium.world.base import World
    from distortium.world.ground.ground import Ground

    pygame.display.set_mode((1, 1))
    played: list[str] = []
    monkeypatch.setattr(SoundBank.shared(), "play", lambda cue: played.append(str(cue)) or True)
    health = Health(5)
    feedback = HurtFeedback(health)
    world = World(Background([]), Ground([]), vfx=VfxLibrary(AssetManager(Config.ASSETS_DIR)))
    feedback.bind(world)
    health.damage(1)
    assert feedback.intensity == 1.0
    assert world.frozen > 0
    assert world.trauma > 0
    assert str(SoundCue.HURT) in played
    feedback.update(HurtFeedback.FLASH_TIME)
    assert feedback.intensity == 0.0


def test_boss_cleared_shows_banner_and_victory_cue(dummy_pygame: None, monkeypatch: pytest.MonkeyPatch) -> None:
    from pygame import Rect

    from distortium.levels.boss_encounter import ArenaCleared
    from distortium.levels.level_events import LevelCompleted, LevelEvents
    from distortium.ui.banner import Banner
    from distortium.world.background.base import Background
    from distortium.world.base import World
    from distortium.world.ground.ground import Ground

    pygame.display.set_mode((1, 1))
    played: list[str] = []
    monkeypatch.setattr(SoundBank.shared(), "play", lambda cue: played.append(str(cue)) or True)

    class _Fight:
        boss_proverb = "井底之蛙"
        boss_translation = "La rana en el fondo del pozo"
        cleared = True

    from distortium.levels.boss_encounter import BossEncounter

    world = World(Background([]), Ground([]), vfx=VfxLibrary(AssetManager(Config.ASSETS_DIR)))
    events = LevelEvents()
    completed: list[object] = []
    events.subscribe(completed.append)
    encounter = BossEncounter(Rect(0, 0, 10, 10), 0.0, Vector2(), None, [], lambda *_: None, events)  # type: ignore[arg-type]
    encounter.world = world
    encounter.fight = _Fight()  # type: ignore[assignment]
    encounter.machine.change(ArenaCleared())
    banner = Banner.of(world)
    assert banner.visible
    assert banner.lines == ("井底之蛙", "La rana en el fondo del pozo")
    assert banner.timer.remaining >= 1.5
    assert str(SoundCue.VICTORY) in played
    assert Config.VICTORY_BANNER_TIME >= 1.5
    assert not any(isinstance(e, LevelCompleted) for e in completed)
    encounter.machine.update(BossEncounter.CLEAR_PAUSE)
    assert any(isinstance(e, LevelCompleted) for e in completed)


def test_game_over_says_derrota_and_retry_is_default(dummy_pygame: None, tmp_path: Path) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "derrota-test")
    texts: list[str] = []
    original = renderer.draw_text

    def spy(text: str, *args: object, **kwargs: object) -> None:
        texts.append(text)
        original(text, *args, **kwargs)  # type: ignore[arg-type]

    renderer.draw_text = spy  # type: ignore[method-assign]
    try:
        scene = GameOverScene(_make_flow(tmp_path))
        assert scene.selected_index == GameOverScene.RETRY_INDEX
        renderer.begin_frame((0, 0, 0))
        scene.draw(renderer)
        renderer.end_frame()
        assert "DERROTA" in texts
        assert "El profesor cedió a la niebla" in texts
        assert any(label.startswith("Reintentar") for label in texts)
    finally:
        renderer.close()


def test_level_completion_logs_run_times(dummy_pygame: None, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from distortium.levels.level_events import LevelCompleted

    pygame.display.set_mode((1, 1))
    flow = _make_flow(tmp_path)
    scene = GameplayScene(flow)
    flow.session.tick(42.5)
    scene._on_level_event(LevelCompleted())
    out = capsys.readouterr().out
    assert f"[run] {flow.session.level} completado en 42.5 s (total 42.5 s)" in out
