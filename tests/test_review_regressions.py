
import pygame
import pytest
from pygame import Vector2

from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_tuning import FrogTuning
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.frog.well import WellSystem
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Team
from distortium.entities.health import Health
from distortium.entities.player import Player
from distortium.entities.sound_wave import SoundWave, WaveTier
from distortium.input.input_state import InputState
from distortium.levels.floor_two import FloorTwoLevel
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.levels.professor_rig import ProfessorRig
from distortium.physics.body import Body
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.base import World
from distortium.world.ground.ground import Ground


def test_floor_two_platforms_reachable_by_player_jump(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "f2-jump")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        level = FloorTwoLevel(assets, InputState())
        floor_y = level.FLOOR_ROW * level.TILE_SIZE
        vel_y = -Config.PLAYER_JUMP_SPEED
        y = float(floor_y)
        min_y = y
        for _ in range(120):
            vel_y += Config.GRAVITY * Config.FIXED_DT
            y += vel_y * Config.FIXED_DT
            min_y = min(min_y, y)
            if y >= floor_y:
                break
        max_jump_height = floor_y - min_y
        grid = level._build_grid()
        first_platform_row = max(idx for idx, row in enumerate(grid) if "=" in row)
        platform_height = floor_y - first_platform_row * level.TILE_SIZE
        assert platform_height <= max_jump_height
    finally:
        renderer.close()
        pygame.quit()


def test_sound_wave_hits_large_hurtbox_when_center_is_outside_cone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "cone-test")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        world = World(
            background=__import__("distortium.world.background.base", fromlist=["Background"]).Background([]),
            ground=Ground([]),
            vfx=VfxLibrary(assets),
        )
        target = Entity(
            Vector2(260, 40),
            body=Body(size=Vector2(140, 140), gravity_scale=0.0),
            health=Health(10),
            team=Team.ENEMY,
        )
        world.add(target)
        wave = SoundWave(world.vfx, Vector2(180, 250), Vector2(1, 0), WaveTier.FULL)
        world.add(wave)
        for _ in range(40):
            world.update(Config.FIXED_DT)
        assert target.health is not None
        assert target.health.current < 10
        assert hasattr(wave, "hits_point")
    finally:
        renderer.close()
        pygame.quit()


def test_frog_defeat_clears_active_tadpoles_and_tongue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "frog-clear")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        world = World(
            background=__import__("distortium.world.background.base", fromlist=["Background"]).Background([]),
            ground=Ground([]),
            vfx=VfxLibrary(assets),
        )
        player = Player(Vector2(200, 500), ProfessorAppearance.load(assets, "pixel_art"), InputState())
        world.add(player)
        bounds = ArenaBounds(0.0, 1000.0, 640.0)
        frog_skel = __import__("distortium.animation.skeleton", fromlist=["Skeleton"]).Skeleton.load(
            FrogRig.spec(), assets, FrogTuning.HEIGHT
        )
        well = WellSystem()
        fight = FrogFight(world, player, bounds, 700.0, frog_skel, well)
        world.add_system(fight)
        tadpole = Tadpole(Vector2(400, 480), player)
        tongue = FrogTongue(Vector2(650, 520), Vector2(-1, 0))
        world.add(tadpole)
        world.add(tongue)
        assert fight.frog.health is not None
        fight.frog.health.invulnerability.stop()
        fight.frog.receive_hit(Attack(origin=player.center, source=player, damage=FrogTuning.MAX_HEALTH))
        world.update(Config.FIXED_DT)
        assert not tadpole.alive
        assert not tongue.alive
    finally:
        renderer.close()
        pygame.quit()


def test_professor_weapon_glow_uses_additive_blend() -> None:
    spec = ProfessorRig.spec()
    glow = next(bone for bone in spec.bones if bone.name == ProfessorRig.WEAPON_GLOW)
    assert glow.blend == BlendMode.ADD
