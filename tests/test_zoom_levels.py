'''Los fondos de los pisos con la cámara con zoom: el suelo dibujado llega al pie de lo que la cámara puede mostrar y
el techo del piso 2 cuelga del borde de arriba de la vista.'''
import pytest
from pygame import Rect, Vector2

from distortium.camera.behaviors import CameraBounds, FramePair
from distortium.camera.camera import Camera
from distortium.input.input_state import InputState
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.boss_two_arena import BossTwoArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.floor_two import FloorTwoLevel
from distortium.shared.config import Config
from distortium.world.background.gradient_layer import GradientLayer
from distortium.world.background.image_layer import ImageLayer
from distortium.world.ground.strip_layer import StripLayer

VIEWPORT = Vector2(Config.W_WIDTH, Config.W_HEIGHT)


class Keys:
    def __getitem__(self, key : int) -> bool:
        return False


def quiet_input() -> InputState:
    return InputState(source=Keys, mouse_source=lambda: (False, False, False), pointer_source=lambda: (0, 0))


def strip_of(level) -> StripLayer:
    return next(layer for layer in level.world.ground.layers if isinstance(layer, StripLayer))


@pytest.mark.parametrize("height", [480, 640, 736, 864])
def test_reach_below_covers_the_lowest_view_at_the_zoom_floor(height):
    bounds = Rect(0, 0, 2000, height)
    camera = Camera(VIEWPORT, bounds=CameraBounds(bounds))
    camera.zoom.jump_to(FramePair.ZOOM_FLOOR)
    camera.position = camera.bounds.clamp(Vector2(0, 10_000), camera.view_size)
    lowest = camera.position.y + camera.view_size.y
    assert lowest + camera.shake.max_offset.y + Config.CAMERA_QUAKE_AMPLITUDE <= bounds.bottom + Camera.reach_below(bounds)


@pytest.mark.parametrize("level_class", [FloorOneLevel, FloorTwoLevel, BossOneArenaLevel, BossTwoArenaLevel])
def test_ground_strip_reaches_the_bottom_of_what_the_camera_shows(assets, level_class):
    level = level_class(assets, quiet_input())
    strip = strip_of(level)
    strip_bottom = strip.offset.y + strip.image.get_height()
    assert strip_bottom >= level.bounds.bottom + Camera.reach_below(level.bounds)


def test_stacked_strip_keeps_the_tile_scale(assets):
    level = FloorTwoLevel(assets, quiet_input())
    strip = strip_of(level)
    ground = FloorTwoLevel._scaled(assets.load_image(FloorTwoLevel.GROUND_STRIP), FloorTwoLevel.GROUND_HEIGHT)
    assert strip.image.get_width() == ground.get_width()
    assert strip.image.get_height() > ground.get_height()


@pytest.mark.parametrize("level_class", [FloorTwoLevel, BossTwoArenaLevel])
def test_floor_two_background_stands_on_the_floor(assets, level_class):
    level = level_class(assets, quiet_input())
    floor_top = FloorTwoLevel._floor_row() * FloorTwoLevel.TILE_SIZE
    layers = [layer for layer in level.world.background.layers if isinstance(layer, (ImageLayer, GradientLayer))]
    anchored = [layer for layer in layers if isinstance(layer, ImageLayer)]
    assert anchored
    for layer in anchored:
        assert layer.parallax.y == 1.0                                  # la cámara no los corre: no dependen de la vista
        base = layer.offset.y + layer.image.get_height()
        assert base <= floor_top + FloorTwoLevel.WALL_SINK              # ninguno cuelga por debajo del suelo


def test_floor_two_ceiling_hangs_from_the_view_top_and_lifts_out_of_it(assets):
    ceiling = FloorTwoLevel.build_ceiling(assets)
    assert ceiling.layer.parallax.y == 0.0                              # pegado al borde de arriba de la vista
    assert ceiling.layer.offset.y == 0
    assert ceiling.layer.image.get_height() == FloorTwoLevel.NEAR_HEIGHT
    assert FloorTwoLevel.CEILING_LIFT >= FloorTwoLevel.NEAR_HEIGHT      # al subir en la arena sale de la vista
