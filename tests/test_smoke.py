import os

import pygame
import pytest

from distortium.input.input_state import InputState
from distortium.levels.level_registry import LevelRegistry
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


@pytest.mark.parametrize("level_name", LevelRegistry.names())
def test_level_smoke(level_name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "smoke")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        input_state = InputState()
        level = LevelRegistry.create(level_name, assets, input_state)
        for _ in range(600):
            level.world.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, pygame.Vector2(0, 0))
        renderer.end_frame()
    finally:
        renderer.close()
        pygame.quit()
