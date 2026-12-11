'''Cámara dinámica: zoom con tween y golpe, encuadre de dos rectángulos, temblor sostenido, viewport lógico del
renderer (``logical_size``), píxeles con ``Matrix3.scale`` y puntería con el mouse bajo el zoom.'''
import math
import random
from collections import defaultdict

import pytest
from pygame import Rect, Vector2

from distortium.camera.behaviors import (
    CameraBounds,
    CameraZoom,
    DeadZone,
    FramePair,
    LookAhead,
    Quake,
)
from distortium.camera.camera import Camera
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.config import Config
from tests.support import make_controller

DT = Config.FIXED_DT
VIEWPORT = Vector2(Config.W_WIDTH, Config.W_HEIGHT)
ARENA = Rect(0, 0, 1536, 736)


class Subject:
    facing = 1

    def __init__(self, x : float = 0.0, y : float = 0.0) -> None:
        self.center = Vector2(x, y)


@pytest.fixture
def renderer(display):
    renderer = RendererFactory.create("pygame", 320, 240, "prueba")
    yield renderer
    renderer.close()


def settle(camera : Camera, seconds : float = 3.0) -> None:
    for _ in range(int(seconds / DT)):
        camera.update(DT)


def test_zoom_starts_at_the_explore_base():
    assert CameraZoom().current == pytest.approx(Config.CAMERA_ZOOM_EXPLORE)


def test_zoom_tween_reaches_the_target():
    zoom = CameraZoom(base=1.0)
    zoom.zoom_to(2.0)
    for _ in range(int(Config.CAMERA_ZOOM_TWEEN / DT)):
        zoom.update(DT)
    assert 1.8 < zoom.current < 2.0
    for _ in range(int(2.0 / DT)):
        zoom.update(DT)
    assert zoom.current == pytest.approx(2.0, abs=1e-3)


def test_zoom_punch_adds_and_decays_exponentially():
    zoom = CameraZoom(base=1.5)
    zoom.add_punch(0.1)
    zoom.update(DT)
    assert zoom.current > 1.5 * 1.05
    for _ in range(int(2.0 / DT)):
        zoom.update(DT)
    assert zoom.current == pytest.approx(1.5, abs=1e-3)


def test_negative_punch_zooms_out():
    zoom = CameraZoom(base=1.5)
    zoom.add_punch(-0.1)
    zoom.update(DT)
    assert zoom.current < 1.5


def test_zoom_ceiling_caps_the_current_value():
    zoom = CameraZoom(base=1.5)
    zoom.add_punch(0.2)
    zoom.ceiling = 1.4
    zoom.update(DT)
    assert zoom.current == pytest.approx(1.4)


def test_zoom_changes_the_logical_viewport():
    camera = Camera(VIEWPORT, zoom=CameraZoom(base=1.0))
    assert camera.view_size == VIEWPORT
    camera.zoom.zoom_to(2.0)
    settle(camera)
    assert camera.view_size.x == pytest.approx(VIEWPORT.x / 2.0, abs=1)
    assert camera.view_size.y == pytest.approx(VIEWPORT.y / 2.0, abs=1)


def test_default_camera_uses_the_explore_zoom():
    camera = Camera(VIEWPORT)
    assert camera.view_size.x == pytest.approx(VIEWPORT.x / Config.CAMERA_ZOOM_EXPLORE)


def test_zoom_keeps_the_view_centered():
    camera = Camera(VIEWPORT, zoom=CameraZoom(base=1.0), smoothing=0.0)
    camera.position = Vector2(100, 50)
    center = camera.position + camera.view_size / 2
    camera.zoom.zoom_to(2.0)
    settle(camera, 0.5)
    after = camera.position + camera.view_size / 2
    assert (after.x, after.y) == pytest.approx((center.x, center.y), abs=1.0)


def test_bounds_clamp_with_the_logical_viewport():
    bounds = Rect(0, 0, 4000, 1000)
    camera = Camera(VIEWPORT, bounds=CameraBounds(bounds), zoom=CameraZoom(base=2.0), smoothing=0.0)
    camera.follow(Subject(3990, 990))
    settle(camera, 0.2)
    assert camera.position.x + camera.view_size.x == pytest.approx(bounds.right)
    assert camera.position.y + camera.view_size.y == pytest.approx(bounds.bottom)


def test_dead_zone_scales_with_the_zoom():
    dead = DeadZone(Vector2(100, 100))
    viewport = Vector2(400, 400)
    at_one = dead.apply(Vector2(0, 0), Vector2(260, 200), viewport, zoom=1.0)
    at_two = dead.apply(Vector2(0, 0), Vector2(260, 200), viewport, zoom=2.0)
    assert at_one.x == pytest.approx(10)
    assert at_two.x == pytest.approx(35)


def test_look_ahead_scales_with_the_zoom():
    ahead = LookAhead(distance=60.0, speed=100.0)
    ahead.update(1.0, 1)
    assert ahead.offset_at(1.0).x == pytest.approx(60.0, abs=0.1)
    assert ahead.offset_at(2.0).x == pytest.approx(30.0, abs=0.1)


def test_quake_oscillates_vertically_then_stops():
    quake = Quake(amplitude=7.0, frequency=38.0)
    assert quake.offset == Vector2(0, 0)
    quake.start(0.5)
    peaks = []
    for _ in range(int(0.4 / DT)):
        quake.update(DT)
        assert quake.offset.x == 0
        peaks.append(abs(quake.offset.y))
    assert 0 < max(peaks) <= 7.0 + 1e-6
    for _ in range(int(0.3 / DT)):
        quake.update(DT)
    assert quake.offset == Vector2(0, 0)
    assert not quake.active


def test_quake_start_keeps_the_longest_request():
    quake = Quake()
    quake.start(1.0)
    quake.start(0.2)
    assert quake.remaining == pytest.approx(1.0)


def test_quake_moves_the_camera_offset():
    camera = Camera(VIEWPORT, zoom=CameraZoom(base=1.0))
    camera.quake.start(0.5)
    ys = set()
    for _ in range(30):
        camera.update(DT)
        ys.add(camera.offset.y)
    assert len(ys) > 1


class Pair:
    def __init__(self) -> None:
        self.player = Rect(0, 0, 24, 54)
        self.boss = Rect(0, 0, 180, 200)

    def rects(self) -> list[Rect]:
        return [self.player, self.boss]


def view_rect(camera : Camera) -> Rect:
    offset = camera.offset
    size = camera.view_size
    return Rect(offset.x, offset.y, math.floor(size.x), math.floor(size.y))


def test_frame_pair_zoom_is_clamped_to_the_arena_range():
    pair = Pair()
    pair.boss.size = (80, 80)
    pair.player.center, pair.boss.center = (700, 560), (760, 540)
    frame = FramePair(pair.rects)
    assert frame.desired_zoom(VIEWPORT) == pytest.approx(Config.CAMERA_ZOOM_ARENA_MAX)
    pair.player.center, pair.boss.center = (200, 560), (1000, 540)
    assert Config.CAMERA_ZOOM_ARENA_MIN <= frame.desired_zoom(VIEWPORT) < Config.CAMERA_ZOOM_ARENA_MAX


def test_frame_pair_ceiling_always_fits_the_union():
    pair = Pair()
    pair.player.center, pair.boss.center = (100, 560), (1400, 540)
    frame = FramePair(pair.rects)
    zoom = frame.ceiling(VIEWPORT)
    assert FramePair.ZOOM_FLOOR <= zoom < Config.CAMERA_ZOOM_ARENA_MIN
    assert VIEWPORT.x / zoom >= pair.boss.right - pair.player.left


@pytest.mark.parametrize("seed", range(6))
def test_frame_pair_keeps_both_rects_inside_the_view(seed):
    rng = random.Random(seed)
    pair = Pair()
    pair.player.center, pair.boss.center = (300, 560), (1200, 540)
    camera = Camera(VIEWPORT, bounds=CameraBounds(ARENA), zoom=CameraZoom(base=Config.CAMERA_ZOOM_EXPLORE))
    camera.follow(Subject(*pair.player.center))
    camera.frame_pair(FramePair(pair.rects))
    for step in range(int(12.0 / DT)):
        if step % 120 == 0:
            pair.player.center = (rng.randint(60, 1470), rng.randint(300, 600))
            pair.boss.center = (rng.randint(100, 1430), rng.randint(450, 560))
        if step % 400 == 0 and step:
            camera.zoom.add_punch(rng.uniform(-0.1, 0.1))
            camera.shake.add(0.5)
        camera.update(DT)
        view = view_rect(camera)
        assert view.contains(pair.player), (step, view, pair.player)
        assert view.contains(pair.boss), (step, view, pair.boss)


def test_frame_pair_release_returns_to_the_base_zoom():
    pair = Pair()
    pair.player.center, pair.boss.center = (300, 560), (1200, 540)
    camera = Camera(VIEWPORT, bounds=CameraBounds(ARENA))
    camera.follow(Subject(*pair.player.center))
    camera.frame_pair(FramePair(pair.rects))
    settle(camera, 3.0)
    assert camera.zoom.current < Config.CAMERA_ZOOM_EXPLORE
    camera.release_frame()
    settle(camera, 3.0)
    assert camera.zoom.current == pytest.approx(Config.CAMERA_ZOOM_EXPLORE, abs=1e-2)


def test_zoom_floor_fits_a_whole_arena():
    pair = Pair()
    pair.player.center, pair.boss.center = (12, 600), (ARENA.right - 90, 560)
    zoom = FramePair(pair.rects).ceiling(VIEWPORT)
    assert zoom == pytest.approx(FramePair.ZOOM_FLOOR)
    assert VIEWPORT.x / zoom >= ARENA.width + 2 * FramePair.HARD_PADDING - 1e-6


def test_renderer_logical_size_follows_the_view(renderer):
    assert renderer.logical_size == renderer.size
    renderer.view = Matrix3.scale(2.0)
    assert renderer.logical_size == Vector2(160, 120)
    renderer.reset_view()
    assert renderer.logical_size == renderer.size


def test_screenshot_pixels_follow_the_view_scale(renderer):
    red, black = (255, 0, 0), (0, 0, 0)
    renderer.begin_frame(black)
    renderer.view = Matrix3.scale(2.0)
    renderer.fill_rect(Rect(0, 0, 10, 10), red)
    shot = renderer.screenshot()
    renderer.end_frame()
    assert shot.get_at((15, 15))[:3] == red
    assert shot.get_at((25, 25))[:3] == black


def test_screenshot_pixels_with_zoom_out_cover_the_screen(renderer):
    red, black = (255, 0, 0), (0, 0, 0)
    renderer.begin_frame(black)
    renderer.view = Matrix3.scale(0.8)
    logical = renderer.logical_size
    renderer.fill_rect(Rect(0, 0, int(logical.x), int(logical.y)), red)
    shot = renderer.screenshot()
    renderer.end_frame()
    width, height = shot.get_size()
    assert shot.get_at((width - 2, height - 2))[:3] == red
    assert shot.get_at((width // 2, height // 2))[:3] == red


def test_pointer_world_divides_the_pointer_by_the_zoom():
    inp = InputState(source=lambda: defaultdict(bool), pointer_source=lambda: (400, 300))
    inp.update()
    inp.view_offset = Vector2(1000, 200)
    assert inp.pointer_world() == Vector2(1400, 500)
    inp.view_zoom = 2.0
    assert inp.pointer_world() == Vector2(1200, 350)


def test_mouse_aim_uses_the_zoom():
    inp, controller, _, entity, _ = make_controller()
    inp.pointer = Vector2(640, 360)
    inp.view_offset = Vector2(0, 0)
    inp.view_zoom = 2.0
    inp.mouse_held = {Action.ATTACK}
    assert controller._aim(entity) == Vector2(320, 180) - Vector2(entity.center)
