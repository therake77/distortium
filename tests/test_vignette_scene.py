from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from pygame import Surface, Vector2

from distortium.input.input_state import InputState
from distortium.render.renderer_factory import RendererFactory
from distortium.scenes.death_policy import RetryLevel
from distortium.scenes.ending_scene import EndingScene
from distortium.scenes.game_flow import GameFlow
from distortium.scenes.game_session import GameSession
from distortium.scenes.progression import Progression
from distortium.scenes.scene_manager import SceneManager
from distortium.scenes.vignette_scene import (
    VignetteFrame,
    VignetteProfessor,
    VignetteScene,
)
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config

DUMMY_COLOR = (200, 30, 90)


@pytest.fixture
def dummy_pygame(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    try:
        yield
    finally:
        pygame.quit()


def _flow(assets_root: Path) -> GameFlow:
    return GameFlow(
        SceneManager(),
        AssetManager(assets_root),
        InputState(source=lambda: [False] * 512, mouse_source=lambda: (False, False, False)),
        Vector2(Config.W_WIDTH, Config.W_HEIGHT),
        GameSession(Config.START_LEVEL),
        Progression(Config.LEVEL_ORDER),
        RetryLevel(),
    )


def _render(scene: VignetteScene) -> Surface:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "vignette-images-test")
    try:
        scene.update(0.5)
        renderer.begin_frame((0, 0, 0))
        scene.draw(renderer)
        renderer.end_frame()
        return renderer.screenshot().copy()
    finally:
        renderer.close()


def test_frames_declare_professor_only_on_vignettes_three_to_six() -> None:
    with_professor = [i for i, frame in enumerate(VignetteScene.INTRO_VIGNETTES) if frame.professor is not None]
    assert with_professor == [2, 3, 4, 5]
    assert all(frame.professor is None for frame in VignetteScene.ENDING_VIGNETTES)
    assert all(frame.image is not None for frame in VignetteScene.INTRO_VIGNETTES + VignetteScene.ENDING_VIGNETTES)


def test_missing_image_falls_back_to_procedural_scene(dummy_pygame: None, tmp_path: Path) -> None:
    (tmp_path / "sprites").symlink_to(Config.ASSETS_DIR / "sprites", target_is_directory=True)
    (tmp_path / "vfx").symlink_to(Config.ASSETS_DIR / "vfx", target_is_directory=True)
    assert not (tmp_path / "vignettes").exists()
    scene = VignetteScene.intro(_flow(tmp_path))
    for _ in scene.frames:
        _render(scene)
        scene.index = min(scene.index + 1, len(scene.frames) - 1)
    assert all(image is None for image in scene._images.values())


def test_story_cinematic_renders_intro_and_ending_layers(dummy_pygame: None) -> None:
    flow = _flow(Config.ASSETS_DIR)
    for factory in (VignetteScene.intro, VignetteScene.ending):
        scene = factory(flow)
        for idx, frame in enumerate(scene.frames):
            assert scene._cinematic.supports_story_art(frame.kind)
            scene.index = idx
            scene._elapsed = 0.0
            shot_a = _render(scene)
            scene.update(1.5)
            shot_b = _render(scene)
            diff = [
                (x, y)
                for x in range(120, 1160, 16)
                for y in range(80, 540, 16)
                if shot_a.get_at((x, y)) != shot_b.get_at((x, y))
            ]
            assert diff
    intro_scene = VignetteScene.intro(flow)
    intro_scene.index = 3
    _render(intro_scene)
    assert intro_scene._cinematic._skeleton is not None
    assert all(
        bone.name not in ("weapon_back", "weapon_hand", "weapon_glow")
        for bone in intro_scene._cinematic._skeleton.rig.bones
    )


def test_ending_scene_renders_story_well_and_professor(dummy_pygame: None) -> None:
    sky = EndingScene(_flow(Config.ASSETS_DIR))
    assert sky._supports_story_art()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "ending-sky-test")
    try:
        sky.update(0.6)
        renderer.begin_frame((0, 0, 0))
        sky.draw(renderer)
        renderer.end_frame()
        shot_a = renderer.screenshot().copy()
        sky.update(1.5)
        renderer.begin_frame((0, 0, 0))
        sky.draw(renderer)
        renderer.end_frame()
        shot_b = renderer.screenshot().copy()
    finally:
        renderer.close()
    assert any(
        shot_a.get_at((x, y)) != shot_b.get_at((x, y))
        for x in range(420, 860, 24)
        for y in range(120, 620, 24)
    )


def test_image_is_loaded_and_scaled_to_frame(dummy_pygame: None, tmp_path: Path) -> None:
    (tmp_path / "vignettes").mkdir()
    dummy = Surface((560, 255))
    dummy.fill(DUMMY_COLOR)
    pygame.image.save(dummy, str(tmp_path / "vignettes" / "dummy.png"))
    frame = VignetteFrame("office_night", "t", "l", image="vignettes/dummy.png")
    scene = VignetteScene(_flow(tmp_path), (frame,), lambda: None)
    shot = _render(scene)
    assert shot.get_at((640, 300))[:3] == DUMMY_COLOR
    assert scene._images["vignettes/dummy.png"].get_size() == (1120, 510)


def test_corrupt_image_falls_back(dummy_pygame: None, tmp_path: Path) -> None:
    (tmp_path / "vignettes").mkdir()
    (tmp_path / "vignettes" / "bad.png").write_bytes(b"not a png")
    frame = VignetteFrame("monitor", "t", "l", image="vignettes/bad.png")
    scene = VignetteScene(_flow(tmp_path), (frame,), lambda: None)
    _render(scene)
    assert scene._images["vignettes/bad.png"] is None


def test_professor_is_drawn_as_black_rig_silhouette(dummy_pygame: None) -> None:
    flow = _flow(Config.ASSETS_DIR)
    professor = VignetteProfessor("idle", (0.5, 0.9), 150.0)
    bare = VignetteScene(flow, (VignetteFrame("mist", "t", "l"),), lambda: None)
    rigged = VignetteScene(flow, (VignetteFrame("mist", "t", "l", professor=professor),), lambda: None)
    bare_shot = _render(bare)
    rigged_shot = _render(rigged)
    assert rigged._skeleton is not None
    changed = [
        (x, y)
        for x in range(560, 720, 4)
        for y in range(300, 520, 4)
        if bare_shot.get_at((x, y)) != rigged_shot.get_at((x, y))
    ]
    assert changed


def test_mist_and_fork_vignettes_spawn_particles_inside_frame(dummy_pygame: None) -> None:
    flow = _flow(Config.ASSETS_DIR)
    for kind in ("mist", "other_side"):
        scene = VignetteScene(flow, (VignetteFrame(kind, "t", "l"),), lambda: None)
        _render(scene)
        _render(scene)
        assert scene._particles is not None
        assert scene._particles.pool.alive > 0


def test_other_vignettes_have_no_particles(dummy_pygame: None) -> None:
    scene = VignetteScene(_flow(Config.ASSETS_DIR), (VignetteFrame("door", "t", "l"),), lambda: None)
    _render(scene)
    assert scene._particles is None


def test_title_scene_draws_ambient_particles(dummy_pygame: None) -> None:
    from distortium.scenes.title_scene import TitleScene

    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "title-particles-test")
    try:
        scene = TitleScene(_flow(Config.ASSETS_DIR))
        for _ in range(3):
            scene.update(0.5)
            renderer.begin_frame((0, 0, 0))
            scene.draw(renderer)
            renderer.end_frame()
    finally:
        renderer.close()
    assert scene._particles.pool.alive > 0
