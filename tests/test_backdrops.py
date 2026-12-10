import pygame
import pytest
from pygame import Rect, Vector2

from distortium.render.renderer_factory import RendererFactory
from distortium.world.backdrops import (
    FLOOR_1,
    FLOOR_2,
    FLOOR_3,
    FloorPalette,
    ProceduralBackdrop,
    ProceduralTiles,
    palette_for,
)
from distortium.world.background.base import Background
from distortium.world.background.gradient_layer import GradientLayer
from distortium.world.background.image_layer import ImageLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer


def _assert_rgb(color: tuple[int, int, int]) -> None:
    assert len(color) == 3
    assert all(0 <= channel <= 255 for channel in color)


def test_floor_palettes_match_art_direction() -> None:
    assert isinstance(FLOOR_1, FloorPalette)
    assert isinstance(FLOOR_2, FloorPalette)
    assert isinstance(FLOOR_3, FloorPalette)

    assert FLOOR_1.floor_id == 1
    assert FLOOR_1.accent == (0xC8, 0x37, 0x2D)
    assert FLOOR_2.floor_id == 2
    assert FLOOR_2.accent == (0xCF, 0xC8, 0xB8)
    assert FLOOR_3.floor_id == 3
    assert FLOOR_3.accent == (0xFF, 0xF6, 0xD8)

    assert palette_for(1) is FLOOR_1
    assert palette_for(2) is FLOOR_2
    assert palette_for(3) is FLOOR_3

    for palette in (FLOOR_1, FLOOR_2, FLOOR_3):
        for color in (
            palette.sky_top,
            palette.sky_mid,
            palette.sky_horizon,
            palette.fog,
            palette.l0,
            palette.l1,
            palette.l2,
            palette.l3,
            palette.l4,
            palette.ground_tint,
            palette.accent,
        ):
            _assert_rgb(color)

    with pytest.raises(ValueError):
        palette_for(99)


def test_procedural_backdrop_surface_caching(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    try:
        ProceduralBackdrop.clear_cache()
        strips_a = ProceduralBackdrop.strips_for(2, 640, 360)
        strips_b = ProceduralBackdrop.strips_for(2, 640, 360)
        strips_other_size = ProceduralBackdrop.strips_for(2, 800, 600)
        strips_other_floor = ProceduralBackdrop.strips_for(3, 640, 360)

        assert strips_a is strips_b
        assert strips_a.sky_gradient is strips_b.sky_gradient
        assert strips_a.horizon_fog is strips_b.horizon_fog
        assert strips_a.darkness_gradient is strips_b.darkness_gradient
        assert strips_a.l4 is strips_b.l4
        assert strips_a.l3 is strips_b.l3
        assert strips_a.l2 is strips_b.l2
        assert strips_a.l0 is strips_b.l0

        assert strips_other_size is not strips_a
        assert strips_other_floor is not strips_a
        assert strips_a.sky_gradient.get_width() == 1
        assert strips_a.horizon_fog.get_width() == 1
        assert strips_a.darkness_gradient.get_width() == 1
        assert strips_a.starry_sky is None
        assert strips_other_floor.starry_sky is not None

        strips_f1_stars = ProceduralBackdrop.strips_for(1, 640, 360, include_stars=True)
        assert strips_f1_stars.starry_sky is not None
        assert ProceduralBackdrop.strips_for(1, 640, 360, include_stars=True).starry_sky is strips_f1_stars.starry_sky
    finally:
        pygame.quit()


def test_procedural_backdrop_builds_renderer_only_layers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    try:
        ProceduralBackdrop.clear_cache()
        backdrop = ProceduralBackdrop(3, 640, 360)
        background, foreground = backdrop.build()

        assert isinstance(background, Background)
        assert isinstance(foreground, Background)
        assert len(background.layers) >= 7
        assert all(isinstance(layer, (GradientLayer, ImageLayer)) for layer in background.layers)
        assert any(isinstance(layer, GradientLayer) for layer in background.layers)
        assert any(isinstance(layer, ImageLayer) for layer in background.layers)
        assert len(foreground.layers) == 1
        assert isinstance(foreground.layers[0], SlidingLayer)
    finally:
        pygame.quit()


def test_procedural_tiles_caching_and_autotile_compatibility(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    try:
        ProceduralTiles.clear_cache()
        set_f2_a = ProceduralTiles.for_floor(2, 32)
        set_f2_b = ProceduralTiles.for_floor(2, 32)
        set_f3 = ProceduralTiles.for_floor(3, 32)
        set_f2_48 = ProceduralTiles.for_floor(2, 48)

        assert set_f2_a is set_f2_b
        assert set_f2_a is not set_f3
        assert set_f2_a is not set_f2_48

        for tile_set in (set_f2_a, set_f3):
            assert tile_set.floor.solid is True
            assert tile_set.floor.one_way is False
            assert tile_set.floor.autotile is True
            assert tile_set.wall.solid is True
            assert tile_set.wall.one_way is False
            assert tile_set.wall.autotile is True
            assert tile_set.one_way.solid is False
            assert tile_set.one_way.one_way is True
            assert tile_set.one_way.autotile is True
            for material in (tile_set.floor, tile_set.wall, tile_set.one_way):
                assert set(range(16)).issubset(material.pieces.keys())
                for mask in range(16):
                    assert len(material.piece_for(mask)) >= 1
                    assert material.piece_for(mask)[0].frame_at(0.0).get_size() == (32, 32)

        grid = [
            "C..........C",
            "C...====...C",
            "C..........C",
            "C..##..##..C",
            "############",
        ]
        tileset = ProceduralTiles.tileset_for(2, 32)
        layer = TileLayer(grid, tileset, 32)
        ground = Ground([layer])

        solid_hits = ground.solid_in(Rect(0, 4 * 32, 64, 32))
        assert len(solid_hits) == 2
        one_way_hits = ground.solid_in(Rect(4 * 32, 32, 64, 32))
        assert len(one_way_hits) == 2
        assert all(hit[1].one_way for hit in one_way_hits)
    finally:
        pygame.quit()


@pytest.mark.parametrize("floor_id", [1, 2, 3])
def test_render_frame_via_pygame_renderer(floor_id: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", 640, 360, f"backdrop-{floor_id}")
    try:
        ProceduralBackdrop.clear_cache()
        ProceduralTiles.clear_cache()

        backdrop = ProceduralBackdrop(floor_id, 640, 360)
        background, foreground = backdrop.build()
        tileset = ProceduralTiles.tileset_for(floor_id, 32)
        grid = [
            "C..................C",
            "C..................C",
            "C......======......C",
            "C..................C",
            "C..###........###..C",
            "####################",
        ]
        ground = Ground([TileLayer(grid, tileset, 32, origin=Vector2(0, 360 - 6 * 32))])

        def forbid_draw(*_args: object, **_kwargs: object) -> None:
            raise AssertionError("pygame.draw must not be called during frame draw")

        for fn_name in ("rect", "polygon", "line", "lines", "circle", "ellipse", "arc"):
            monkeypatch.setattr(pygame.draw, fn_name, forbid_draw)

        background.update(0.1)
        ground.update(0.1)
        foreground.update(0.1)

        camera = Vector2(32, 0)
        renderer.begin_frame((0, 0, 0))
        background.draw(renderer, camera)
        ground.draw(renderer, camera)
        foreground.draw(renderer, camera)
        shot = renderer.screenshot()
        renderer.end_frame()

        assert shot.get_size() == (640, 360)
        assert shot.get_at((320, 120))[:3] != (0, 0, 0) or shot.get_at((320, 200))[:3] != (0, 0, 0)
    finally:
        renderer.close()
        pygame.quit()
