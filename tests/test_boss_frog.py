from __future__ import annotations

import random
from collections.abc import Iterator

import pygame
import pytest
from pygame import Vector2

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.skeleton import Skeleton
from distortium.bosses.frog import (
    Frog,
    FrogClips,
    FrogEvent,
    FrogFight,
    FrogRig,
    FrogTongue,
    FrogTuning,
    Tadpole,
    WellSystem,
)
from distortium.bosses.frog.frog_states import CoverSky, OnBack, SlamJump
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.perfect_chord import PerfectChord
from distortium.entities.player import Player
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.levels.floor_three import FloorThreeLevel
from distortium.levels.level_events import (
    ArenaLocked,
    CheckpointReached,
    LevelCompleted,
    LevelEvent,
    PlayerDied,
)
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.render.renderer_factory import RendererFactory
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.hud import Hud
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.backdrops import FLOOR_3
from distortium.world.background.base import Background
from distortium.world.background.image_layer import ImageLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class RecordingInput(InputState):
    def __init__(self) -> None:
        super().__init__()
        self.held_actions: set[Action] = set()
        self.pressed_actions: set[Action] = set()
        self.released_actions: set[Action] = set()

    def clear_frame(self) -> None:
        self.pressed_actions.clear()
        self.released_actions.clear()

    def tap(self, action: Action) -> None:
        self.held_actions.add(action)
        self.pressed_actions.add(action)

    def is_held(self, action: Action) -> bool:
        return action in self.held_actions

    def was_pressed(self, action: Action) -> bool:
        return action in self.pressed_actions

    def was_released(self, action: Action) -> bool:
        return action in self.released_actions


def _make_world(assets: AssetManager, floor_y: int = 500, width: int = 1280) -> tuple[World, ArenaBounds]:
    ts = 32
    cols = width // ts
    rows = 20
    floor_row = floor_y // ts
    grid = ["." * cols if r < floor_row else "#" * cols for r in range(rows)]
    ground = Ground([TileLayer(grid, {"#": Material.invisible(solid=True)}, ts)])
    world = World(Background([]), ground, vfx=VfxLibrary(assets))
    return world, ArenaBounds(0.0, float(width), float(floor_row * ts))


def _make_player(assets: AssetManager, input_state: InputState, x: float, floor_y: float) -> Player:
    return Player(Vector2(x, floor_y - Player.BODY_HEIGHT), ProfessorAppearance.load(assets), input_state)


@pytest.fixture
def sdl_dummy(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        yield
    finally:
        pygame.quit()


def test_frog_rig_and_clips_load_all_poses_and_contacts(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    rig = FrogRig.spec()
    by_name = {bone.name: bone for bone in rig.bones}
    assert len(by_name["pie_near"].contacts) >= 2
    assert len(by_name["pie_far"].contacts) >= 2

    skeleton = Skeleton.load(rig, assets, FrogTuning.HEIGHT)
    assert skeleton.height == pytest.approx(FrogTuning.HEIGHT, abs=4.0)

    lib = PoseLibrary(FrogRig.pack())
    idle = lib.pose("idle", grounded=1.0)
    mouth_pt = skeleton.punto(idle, FrogRig.HEAD, FrogRig.MOUTH_LOCAL)
    assert mouth_pt.y < 0

    clips = FrogClips.all(lib)
    expected = {
        FrogClips.IDLE,
        FrogClips.JUMP_LOAD,
        FrogClips.JUMP_AIR,
        FrogClips.TONGUE_WINDUP,
        FrogClips.TONGUE_STRIKE,
        FrogClips.CROAK,
        FrogClips.COVER_SKY,
        FrogClips.ON_BACK,
        FrogClips.DISSOLVE,
    }
    assert expected.issubset(clips.keys())
    for name in expected:
        assert clips[name].sample(0.1).angles


def test_well_system_widens_on_hits_and_opens_sky_on_death(sdl_dummy: None) -> None:
    sky_strip = pygame.Surface((64, 64), pygame.SRCALPHA)
    ceiling = SlidingLayer(ImageLayer(sky_strip, offset=Vector2(0, 0), repeat_x=True, repeat_y=False))
    well = WellSystem(ceiling=ceiling)
    initial = well.opening
    assert not well.sky_opened

    well.widen()
    for _ in range(30):
        well.update(1 / 60)
    assert well.opening > initial
    assert well.hits_taken == 1
    assert ceiling.shift.y < 0

    well.open_sky()
    for _ in range(120):
        well.update(1 / 60)
    assert well.sky_opened
    assert well.opening == pytest.approx(1.0, abs=1e-3)
    assert ceiling.shift.y <= -FrogTuning.WELL_CEILING_LIFT + 1.0


def test_frog_tongue_gold_parry_pins_two_second_platform(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    inp = RecordingInput()
    player = _make_player(assets, inp, 360.0, arena.floor_y)
    player.facing = 1
    world.add(player)

    tongue = FrogTongue(
        origin=Vector2(560.0, arena.floor_y - 60.0),
        direction=Vector2(-1.0, 0.0),
        max_length=FrogTuning.TONGUE_LENGTH,
        windup=0.05,
    )
    world.add(tongue)
    assert tongue.parryable

    for _ in range(5):
        world.update(Config.FIXED_DT)

    inp.tap(Action.PARRY)
    world.update(Config.FIXED_DT)
    inp.clear_frame()
    assert player.parry.window.active

    for _ in range(30):
        world.update(Config.FIXED_DT)
        if tongue.pinned:
            break

    assert tongue.pinned
    assert tongue.platform_layer is not None
    assert tongue.platform_layer in world.ground.layers
    assert tongue.platform_layer.collidable

    player.position = Vector2(tongue.origin.x - 120.0, tongue.origin.y - Player.BODY_HEIGHT - 28.0)
    assert player.body is not None
    player.body.velocity = Vector2(0.0, 120.0)
    landed_on_tongue = False
    for _ in range(45):
        world.update(Config.FIXED_DT)
        if player.body.contacts.down and player.rect.bottom <= tongue.origin.y + 12.0:
            landed_on_tongue = True
            break
    assert landed_on_tongue

    for _ in range(int(FrogTuning.TONGUE_PIN_TIME / Config.FIXED_DT) + 10):
        world.update(Config.FIXED_DT)
    assert not tongue.alive
    assert tongue.platform_layer not in world.ground.layers


def test_frog_slam_jump_places_floor_mark_shadow(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    inp = RecordingInput()
    player = _make_player(assets, inp, 300.0, arena.floor_y)
    world.add(player)
    skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)
    frog = Frog(
        Vector2(800.0, arena.floor_y - FrogTuning.BODY_SIZE[1]),
        skeleton,
        player,
        arena,
        random.Random(1),
    )
    world.add(frog)
    frog.machine.change(SlamJump(300.0))

    world.update(Config.FIXED_DT)
    marks = [e for e in world.entities if isinstance(e, FloorMark)]
    assert len(marks) == 1
    assert abs(marks[0].position.x - 300.0) < 24.0
    assert marks[0].floor_y == arena.floor_y

    for _ in range(180):
        world.update(Config.FIXED_DT)
        if not frog.machine.is_in(SlamJump):
            break
    assert not frog.machine.is_in(SlamJump)
    assert not any(isinstance(e, FloorMark) and e.alive for e in world.entities)


def test_frog_croak_pulls_player_toward_center(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    inp = RecordingInput()
    player = _make_player(assets, inp, 200.0, arena.floor_y)
    world.add(player)
    skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)
    frog = Frog(
        Vector2(arena.center_x - FrogTuning.BODY_SIZE[0] / 2, arena.floor_y - FrogTuning.BODY_SIZE[1]),
        skeleton,
        player,
        arena,
        random.Random(2),
    )
    world.add(frog)

    start_x = player.center.x
    frog.trigger_croak()
    for _ in range(90):
        world.update(Config.FIXED_DT)

    assert player.center.x > start_x


def test_tadpoles_spawn_in_threes_cached_palette_and_die_to_attacks(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    inp = RecordingInput()
    player = _make_player(assets, inp, 200.0, arena.floor_y)
    world.add(player)
    skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)
    frog = Frog(
        Vector2(700.0, arena.floor_y - FrogTuning.BODY_SIZE[1]),
        skeleton,
        player,
        arena,
        random.Random(3),
    )
    world.add(frog)
    frog.spawn_tadpoles(world)

    tadpoles = [e for e in world.entities if isinstance(e, Tadpole)]
    assert len(tadpoles) == FrogTuning.TADPOLE_GROUP_SIZE == 3
    frames_a = Tadpole.cached_frames()
    frames_b = Tadpole.cached_frames()
    assert frames_a[0] is frames_b[0]

    center_px = frames_a[0].get_at((frames_a[0].get_width() // 2, frames_a[0].get_height() // 2))
    palette_colors = {FLOOR_3.accent, FLOOR_3.l1, FLOOR_3.l2, FLOOR_3.l3, FLOOR_3.l4}
    assert (center_px.r, center_px.g, center_px.b) in palette_colors

    renderer = RendererFactory.create("pygame", 640, 360, "tadpole")
    try:
        renderer.begin_frame((0, 0, 0))
        for tp in tadpoles:
            tp.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
    finally:
        renderer.close()

    result = tadpoles[0].receive_hit(Attack(origin=player.center, source=player, damage=1))
    assert result == HitResult.KILLED
    world.update(Config.FIXED_DT)
    assert not tadpoles[0].alive


def test_phase_two_cover_sky_airborne_hit_crashes_on_back(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    inp = RecordingInput()
    player = _make_player(assets, inp, 500.0, arena.floor_y)
    world.add(player)
    skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)
    frog = Frog(
        Vector2(arena.center_x - FrogTuning.BODY_SIZE[0] / 2, arena.floor_y - FrogTuning.BODY_SIZE[1]),
        skeleton,
        player,
        arena,
        random.Random(4),
    )
    events: list[FrogEvent] = []
    frog.subscribe(events.append)
    world.add(frog)

    assert frog.health is not None
    frog.health.damage(FrogTuning.MAX_HEALTH * 0.55)
    assert frog.phase_two

    frog.machine.change(CoverSky())
    for _ in range(35):
        world.update(Config.FIXED_DT)
        if frog.body is not None and not frog.body.contacts.down:
            break
    assert frog.machine.is_in(CoverSky)
    assert frog.body is not None and not frog.body.contacts.down

    hit = frog.receive_hit(Attack(origin=player.center, source=player, damage=2))
    assert hit.landed
    assert frog.machine.is_in(OnBack)
    assert FrogEvent.CRASHED_ON_BACK in events


def test_frog_fight_readout_widens_well_and_clears_on_death(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    inp = RecordingInput()
    player = _make_player(assets, inp, 240.0, arena.floor_y)
    world.add(player)
    well = WellSystem()
    world.foreground.layers.append(well)
    skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)

    fight = FrogFight(world, player, arena, arena.center_x + 120.0, skeleton, well, rng=random.Random(5))
    world.add_system(fight)

    assert fight.boss_name == "La Rana en el Pozo"
    assert fight.boss_proverb == "井底之蛙"
    assert fight.boss_fraction == pytest.approx(1.0)
    assert fight.regen_fraction == 0.0
    assert not fight.cleared

    initial_opening = well.opening
    fight.frog.receive_hit(Attack(origin=player.center, source=player, damage=5))
    world.update(Config.FIXED_DT)
    assert well.target_opening > initial_opening

    assert fight.frog.health is not None
    fight.frog.health.invulnerability.stop()
    fight.frog.receive_hit(Attack(origin=player.center, source=player, damage=FrogTuning.MAX_HEALTH))
    assert well.sky_opened

    for _ in range(int(FrogTuning.DISSOLVE_TIME / Config.FIXED_DT) + 30):
        world.update(Config.FIXED_DT)
    assert fight.cleared
    assert well.opening == pytest.approx(1.0, abs=1e-2)


def test_floor_three_level_smoke_and_events(sdl_dummy: None) -> None:
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "floor3")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        inp = RecordingInput()
        level = FloorThreeLevel(assets, inp)
        for _ in range(600):
            level.world.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
        assert isinstance(level.world.hud.layers[0], Hud)

        checkpoint_session = GameSession("piso3")
        checkpoint_session.reach_checkpoint(Vector2(level.encounter.checkpoint))
        arena_level = FloorThreeLevel(assets, inp, checkpoint_session)
        arena_events: list[LevelEvent] = []
        arena_level.events.subscribe(arena_events.append)
        arena_level.world.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        arena_level.world.draw(renderer, Vector2(arena_level.arena_rect.x, 200.0))
        renderer.end_frame()

        assert any(isinstance(e, ArenaLocked) for e in arena_events)
        assert any(isinstance(e, CheckpointReached) for e in arena_events)
        assert isinstance(arena_level.encounter.fight, FrogFight)

        fight = arena_level.encounter.fight
        assert fight.frog.health is not None
        fight.frog.health.invulnerability.stop()
        fight.frog.receive_hit(Attack(origin=arena_level.player.center, source=arena_level.player, damage=FrogTuning.MAX_HEALTH))
        for _ in range(int((FrogTuning.DISSOLVE_TIME + 2.0) / Config.FIXED_DT)):
            arena_level.world.update(Config.FIXED_DT)
        assert any(isinstance(e, LevelCompleted) for e in arena_events)

        death_level = FloorThreeLevel(assets, inp, checkpoint_session)
        death_events: list[LevelEvent] = []
        death_level.events.subscribe(death_events.append)
        assert death_level.player.health is not None
        death_level.player.health.damage(Config.PLAYER_MAX_HEALTH)
        for _ in range(300):
            death_level.world.update(Config.FIXED_DT)
        assert any(isinstance(e, PlayerDied) for e in death_events)
    finally:
        renderer.close()


def test_frog_tuning_after_fast_combat() -> None:
    assert FrogTuning.MAX_HEALTH == 34


def test_perfect_chord_stuns_frog_on_back(sdl_dummy: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    world, arena = _make_world(assets, floor_y=512)
    player = _make_player(assets, RecordingInput(), 600.0, arena.floor_y)
    world.add(player)
    skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)
    frog = Frog(Vector2(760.0, arena.floor_y - FrogTuning.BODY_SIZE[1]), skeleton, player, arena, random.Random(1))
    world.add(frog)
    assert frog.health is not None
    start = frog.health.current
    world.add(PerfectChord(world.vfx, Vector2(player.center), player))
    world.update(Config.FIXED_DT)
    assert frog.health.current == start - Config.CHORD_DAMAGE
    assert frog.on_back
