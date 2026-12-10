import time

import pygame
import pytest

from distortium.game import Game
from distortium.input.input_state import InputState
from distortium.levels.level_registry import LevelRegistry
from distortium.render.renderer_factory import RendererFactory
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.ending_scene import EndingScene
from distortium.scenes.game_flow import GameFlow
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.game_session import GameSession
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.scene_manager import SceneManager
from distortium.scenes.title_scene import TitleScene
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.rig_pack.validate import validate_pack

PACK_DIRS = (
    "Distortium_Jefe1_Tigre",
    "Distortium_Jefe1b_Susurrante",
    "Distortium_Jefe2_Cofre",
    "Distortium_Jefe3_Rana",
    "Distortium_Personaje",
    "arma",
)


def _advance_transition(flow: GameFlow) -> None:
    for _ in range(300):
        flow.scenes.update(0.05)
        if not flow.scenes.transitioning:
            return
    raise AssertionError("Transition did not finish in time")


@pytest.mark.parametrize("pack_name", PACK_DIRS)
def test_all_six_packs_validate(pack_name: str) -> None:
    errors = validate_pack(Config.ASSETS_DIR / "sprites" / "new" / pack_name)
    assert errors == [], f"{pack_name}: {errors}"


def test_registry_and_config_include_all_three_floors() -> None:
    assert {"pasillo", "piso1", "piso2", "piso3", "jefe1"} <= set(LevelRegistry.names())
    assert Config.LEVEL_ORDER == ("piso1", "piso2", "piso3")
    assert Config.START_IN_MENU is True


def test_full_game_progression_and_game_over_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "integration-flow")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        input_state = InputState()
        scenes = SceneManager()
        flow = GameFlow(
            scenes,
            assets,
            input_state,
            pygame.Vector2(Config.W_WIDTH, Config.W_HEIGHT),
            GameSession(Config.START_LEVEL),
            Progression(Config.LEVEL_ORDER),
            GameOverPolicy(),
        )

        flow.start_title()
        assert isinstance(scenes.current, TitleScene)

        flow.start_intro()
        _advance_transition(flow)
        assert isinstance(scenes.current, VignetteScene)
        assert len(scenes.current.frames) == 6

        flow.start_from_intro()
        _advance_transition(flow)
        assert isinstance(scenes.current, GameplayScene)
        assert flow.session.level == "piso1"

        flow.pause()
        assert isinstance(scenes.current, PauseScene)
        flow.resume()
        assert isinstance(scenes.current, GameplayScene)

        flow.player_died()
        _advance_transition(flow)
        assert isinstance(scenes.current, GameOverScene)
        flow.retry_level()
        _advance_transition(flow)
        assert isinstance(scenes.current, GameplayScene)
        assert flow.session.level == "piso1"

        flow.complete_level()
        _advance_transition(flow)
        assert isinstance(scenes.current, GameplayScene)
        assert flow.session.level == "piso2"

        flow.complete_level()
        _advance_transition(flow)
        assert isinstance(scenes.current, GameplayScene)
        assert flow.session.level == "piso3"

        flow.complete_level()
        _advance_transition(flow)
        assert isinstance(scenes.current, EndingScene)

        flow.start_ending_vignettes()
        _advance_transition(flow)
        assert isinstance(scenes.current, VignetteScene)
        assert len(scenes.current.frames) == 2

        flow.return_to_title()
        _advance_transition(flow)
        assert isinstance(scenes.current, TitleScene)
    finally:
        renderer.close()
        pygame.quit()


def test_game_starts_in_title_menu_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    game = Game()
    try:
        assert isinstance(game.scenes.current, TitleScene)
    finally:
        game.renderer.close()
        pygame.quit()


@pytest.mark.parametrize("floor_name", ("piso1", "piso2", "piso3"))
def test_floor_load_and_frame_budget_pygame(floor_name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, f"perf-{floor_name}")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        input_state = InputState()
        t0 = time.perf_counter()
        level = LevelRegistry.create(floor_name, assets, input_state)
        load_s = time.perf_counter() - t0
        assert load_s <= 2.5, f"{floor_name} load took {load_s:.3f}s"

        frame_ms: list[float] = []
        for _ in range(120):
            start = time.perf_counter()
            level.world.update(Config.FIXED_DT)
            renderer.begin_frame((12, 10, 14))
            level.world.draw(renderer, pygame.Vector2(0, 0))
            renderer.end_frame()
            frame_ms.append((time.perf_counter() - start) * 1000.0)
        p95 = sorted(frame_ms)[int(0.95 * len(frame_ms))]
        assert p95 <= 16.7, f"{floor_name} frame p95={p95:.2f}ms"
    finally:
        renderer.close()
        pygame.quit()
