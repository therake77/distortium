import random

import pygame
import pytest
from pygame import Rect, Vector2

from distortium.render.pygame_renderer import PygameRenderer
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.particles.burst_layer import BurstLayer
from distortium.vfx.particles.particle_emitter import (
    Burst,
    EmitterSpec,
    ParticleEmitter,
)
from distortium.vfx.particles.particle_kind import ParticleKind
from distortium.vfx.particles.particle_pool import ParticlePool
from distortium.vfx.particles.particle_tuning import ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.background_layer import BackgroundLayer


class RecordingRenderer:
    size = Vector2(800, 600)
    logical_size = size

    def __init__(self) -> None:
        self.calls = []

    def draw(self, image, position, **kwargs) -> None:
        self.calls.append((image, Vector2(position), kwargs))


@pytest.fixture
def vfx(display):
    return VfxLibrary(AssetManager(Config.ASSETS_DIR))


def spawn(pool, x=100.0, y=100.0, life=1.0, kind=ParticleKind.MOTE):
    return pool.spawn(kind, x, y, 0.0, 0.0, life, 0, (255, 255, 255))


def test_capacity_never_grows_and_overflow_is_dropped(vfx):
    pool = ParticlePool(4, vfx)
    results = [spawn(pool) for _ in range(10)]
    assert results.count(True) == 4
    assert pool.alive == 4
    assert len(pool._x) == 4


def test_dead_slots_are_recycled(vfx):
    pool = ParticlePool(2, vfx)
    spawn(pool, life=0.1)
    spawn(pool, life=0.1)
    pool.update(0.2)
    assert pool.alive == 0
    assert spawn(pool) and spawn(pool)
    assert pool.alive == 2


def test_particles_move_with_velocity(vfx):
    pool = ParticlePool(1, vfx)
    pool.spawn(ParticleKind.MOTE, 0.0, 0.0, 10.0, -20.0, 5.0, 0, (255, 255, 255))
    pool.update(1.0)
    assert (pool._x[0], pool._y[0]) == (10.0, -20.0)


def test_offscreen_particles_are_culled(vfx):
    pool = ParticlePool(3, vfx)
    spawn(pool, 100, 100)
    spawn(pool, 5000, 100)
    spawn(pool, 100, -4000)
    renderer = RecordingRenderer()
    pool.draw(renderer, Vector2(0, 0))
    assert len(renderer.calls) == 1


def test_camera_offset_moves_the_culling_window(vfx):
    pool = ParticlePool(1, vfx)
    spawn(pool, 5000, 100)
    renderer = RecordingRenderer()
    pool.draw(renderer, Vector2(4800, 0))
    assert len(renderer.calls) == 1


def test_draw_groups_by_kind_in_declaration_order(vfx):
    pool = ParticlePool(6, vfx)
    for kind in (ParticleKind.SPARK, ParticleKind.FLAKE, ParticleKind.LIGHT, ParticleKind.FLAKE, ParticleKind.SPARK):
        spawn(pool, kind=kind)
    renderer = RecordingRenderer()
    pool.draw(renderer, Vector2(0, 0))
    blends = [call[2]["blend"].name for call in renderer.calls]
    assert blends == sorted(blends, key=["NORMAL", "ADD"].index)


def test_alpha_is_quantized_and_scale_untouched(vfx):
    pool = ParticlePool(1, vfx, fade_in=0.5)
    spawn(pool)
    pool.update(0.13)
    renderer = RecordingRenderer()
    pool.draw(renderer, Vector2(0, 0))
    kwargs = renderer.calls[0][2]
    assert kwargs["alpha"] % ParticlePool.ALPHA_STEP == 0
    assert "scale" not in kwargs and "angle" not in kwargs


def test_every_kind_has_at_most_four_sizes_and_cache_is_bounded(vfx):
    for kind in ParticleKind:
        assert 1 <= len(kind.sizes) <= 4
        for _ in range(3):
            vfx.particle_set(kind.asset, kind.sizes)
    cached = [key for key in vfx._scaled if key[0] == "particle"]
    assert len(cached) == sum(len(kind.sizes) for kind in ParticleKind)


def test_burst_emitter_spawns_radially_and_respects_capacity(vfx):
    pool = ParticlePool(5, vfx)
    spec = EmitterSpec(ParticleKind.SPARK, Burst((100.0, 100.0)), (1.0, 1.0), (255, 255, 255))
    spawned = ParticleEmitter(spec, random.Random(1)).emit(pool, Rect(50, 50, 0, 0), 12)
    assert spawned == 5
    assert pool.alive == 5


def test_burst_layer_uses_fixed_capacity(vfx):
    layer = BurstLayer(vfx, random.Random(1))
    for _ in range(40):
        layer.burst(ParticleTuning.PARRY, Vector2(10, 10))
    assert layer.pool.alive == ParticleTuning.BURST_CAPACITY
    layer.update(5.0)
    assert layer.pool.alive == 0


@pytest.mark.parametrize("floor_id", [1, 2, 3])
def test_ambient_layer_stays_within_budget(vfx, floor_id):
    layer = AmbientParticleLayer.for_floor(vfx, floor_id, random.Random(2))
    renderer = RecordingRenderer()
    assert isinstance(layer, BackgroundLayer)
    for _ in range(1200):
        layer.update(1 / 60)
        layer.draw(renderer, Vector2(0, 0))
        assert layer.pool.alive <= ParticleTuning.AMBIENT_CAPACITY
    assert layer.pool.alive > 0
    assert any(call[2]["alpha"] > 0 for call in renderer.calls)


def test_world_exposes_burst_layer(vfx):
    from distortium.world.background.base import Background
    from distortium.world.base import World
    from distortium.world.ground.ground import Ground

    world = World(Background([]), Ground([]), vfx=vfx)
    assert world.particles in world.foreground.layers
    assert world.particles is world.particles          # una sola capa por mundo
    assert world.foreground.layers.count(world.particles) == 1


def test_our_vfx_sheets_are_still_there(vfx):
    # La rama borró estas hojas de VfxLibrary; aquí se quedan junto a las partículas
    for name in ("SWEEP", "FLARE", "WAVE_DASH", "SHAFT_GLOW", "PARTICLES"):
        assert hasattr(VfxLibrary, name)


def test_pygame_renderer_draws_all_particle_kinds(vfx):
    pygame.display.set_mode((64, 64))
    renderer = PygameRenderer(64, 64, "t")
    pool = ParticlePool(2, vfx)
    spawn(pool, 10, 10, kind=ParticleKind.SPARK)
    spawn(pool, 20, 20, kind=ParticleKind.FLAKE)
    renderer.begin_frame((0, 0, 0))
    pool.draw(renderer, Vector2(0, 0))
    renderer.end_frame()
    renderer.close()
