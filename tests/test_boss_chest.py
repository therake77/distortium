from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from typing import cast

import pygame
import pytest
from pygame import Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.bosses.chest import (
    ChestClips,
    ChestFight,
    ChestRig,
    ChestTuning,
    CoinProjectile,
    GemDecoy,
    MirrorChest,
)
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.effects import MistEffect
from distortium.entities.parry import ParryEvent
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.floor_two import FloorTwoLevel
from distortium.levels.level_events import (
    ArenaLocked,
    CheckpointReached,
    LevelCompleted,
    LevelEvent,
    PlayerDied,
)
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.hud import Hud
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


@pytest.fixture
def dummy_assets(monkeypatch: pytest.MonkeyPatch) -> Iterator[AssetManager]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        yield AssetManager(Config.ASSETS_DIR)
    finally:
        pygame.quit()


class _KeyMap:
    def __init__(self, keys: set[int]) -> None:
        self._keys = keys

    def __getitem__(self, key: int) -> bool:
        return key in self._keys


class _ControlledInput:
    def __init__(self) -> None:
        self.keys: set[int] = set()

    def key_source(self) -> _KeyMap:
        return _KeyMap(self.keys)


def _make_arena_world(assets: AssetManager) -> tuple[World, ArenaBounds]:
    mat = Material.invisible(solid=True)
    cols = 48
    rows = 22
    floor_row = 19
    grid = [
        ("C" + "." * (cols - 2) + "C") if y < floor_row else "#" * cols
        for y in range(rows)
    ]
    ts = 32
    world = World(Background([]), Ground([TileLayer(grid, {"#": mat, "C": mat}, ts)]), vfx=VfxLibrary(assets))
    bounds = ArenaBounds(ts, (cols - 1) * ts, floor_row * ts)
    return world, bounds


def _setup_fight(
    assets: AssetManager,
    player_x: float,
    chest_x: float,
) -> tuple[World, ArenaBounds, _ControlledInput, InputState, Player, ChestFight]:
    world, bounds = _make_arena_world(assets)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(
        Vector2(player_x, bounds.floor_y - Player.BODY_HEIGHT),
        ProfessorAppearance.load(assets, "skeleton"),
        input_state,
    )
    skeleton = Skeleton.load(ChestRig.spec(), assets, ChestTuning.HEIGHT)
    fight = ChestFight(world, player, bounds, chest_x, skeleton)
    world.add(player)
    world.add_system(fight)
    return world, bounds, ctrl, input_state, player, fight


def _advance(world: World, input_state: InputState, steps: int = 1, dt: float = Config.FIXED_DT) -> None:
    for _ in range(steps):
        input_state.update()
        world.update(dt)


def _tap(ctrl: _ControlledInput, key: int, world: World, input_state: InputState) -> None:
    ctrl.keys.add(key)
    _advance(world, input_state, 1)
    ctrl.keys.discard(key)


def test_chest_rig_and_clips(dummy_assets: AssetManager) -> None:
    assert ChestRig.PEARL_LOCAL == (36.0, 36.0)
    spec = ChestRig.spec()
    by_name = {bone.name: bone for bone in spec.bones}
    for paw in (
        ChestRig.FRONT_PAW_NEAR,
        ChestRig.FRONT_PAW_FAR,
        ChestRig.REAR_PAW_NEAR,
        ChestRig.REAR_PAW_FAR,
    ):
        assert len(by_name[paw].contacts) > 0

    skeleton = Skeleton.load(spec, dummy_assets, ChestTuning.HEIGHT)
    clips = ChestClips.all()
    expected_clips = {
        ChestClips.IDLE,
        ChestClips.OPEN,
        ChestClips.BITE_WINDUP,
        ChestClips.BITE,
        ChestClips.GEM_RAIN,
        ChestClips.PHASE2,
        ChestClips.STUNNED,
        ChestClips.DISSOLVE,
    }
    assert expected_clips.issubset(clips.keys())

    pearl_pos = skeleton.punto(clips[ChestClips.OPEN].sample(0.0), ChestRig.PEARL_WEAKPOINT, ChestRig.PEARL_LOCAL)
    assert pearl_pos.y < 0.0


def test_chest_pearl_only_weakpoint(dummy_assets: AssetManager, monkeypatch: pytest.MonkeyPatch) -> None:
    world, _bounds, ctrl, input_state, player, fight = _setup_fight(dummy_assets, 400.0, 900.0)
    chest = fight.chest
    assert "crown_f2" in chest.skeleton_visual.hidden
    assert chest.health is not None
    start_hp = chest.health.current

    played_cues: list[str] = []
    monkeypatch.setattr(SoundBank.shared(), "play", lambda cue: played_cues.append(str(cue)) or True)

    _advance(world, input_state, 2)
    assert chest.state == ChestClips.IDLE
    assert not chest.pearl_exposed
    closed_hit = chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=2, source=player))
    assert closed_hit is HitResult.IGNORED
    assert chest.health.current == start_hp
    assert str(SoundCue.DULL_HIT) in played_cues

    chest.open_window()
    _advance(world, input_state, 2)
    assert chest.pearl_exposed
    played_cues.clear()

    box_hit = chest.receive_hit(
        Attack(origin=Vector2(chest.rect.centerx, chest.rect.bottom - 8), damage=2, source=player)
    )
    assert box_hit is HitResult.IGNORED
    assert chest.health.current == start_hp
    assert str(SoundCue.DULL_HIT) in played_cues

    pearl_hit = chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=2))
    assert pearl_hit is HitResult.DAMAGED
    assert chest.health.current == start_hp - 2

    chest.open_window(5.0)
    chest.health.invulnerability.stop()
    pearl_pt = chest.pearl_world_position()
    player.position = Vector2(pearl_pt.x - player.rect.width - 28, pearl_pt.y - Player.BODY_HEIGHT / 2)
    assert player.body is not None
    player.body.contacts.down = False
    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.busy:
        _advance(world, input_state, 1)
    assert chest.health.current < start_hp - 2


def test_chest_gold_bite_parry_stuns_and_exposes_pearl(
    dummy_assets: AssetManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world, bounds, ctrl, input_state, player, fight = _setup_fight(dummy_assets, 700.0, 820.0)
    chest = fight.chest

    played_cues: list[str] = []
    monkeypatch.setattr(SoundBank.shared(), "play", lambda cue: played_cues.append(str(cue)) or True)
    parries: list[ParryEvent] = []
    player.parry.subscribe(parries.append)

    chest.start_bite()
    _advance(world, input_state, 1)
    assert str(SoundCue.GOLDEN_CHIME) in played_cues
    assert chest.state == ChestClips.BITE_WINDUP

    player.position = Vector2(chest.rect.left - player.rect.width - 12, bounds.floor_y - Player.BODY_HEIGHT)
    player.facing = 1
    windup_steps = round(ChestTuning.BITE_WINDUP / Config.FIXED_DT)
    _advance(world, input_state, max(1, windup_steps - 2))
    _tap(ctrl, pygame.K_c, world, input_state)
    _advance(world, input_state, 8)

    assert ParryEvent.SUCCEEDED in parries
    assert chest.state == ChestClips.STUNNED
    assert chest.pearl_exposed
    assert ChestTuning.PARRY_STUN == pytest.approx(1.5)

    assert chest.health is not None
    hp_before = chest.health.current
    res = chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=1))
    assert res is HitResult.DAMAGED
    assert chest.health.current == hp_before - 1


def test_chest_gem_rain_and_bouncing_coins(
    dummy_assets: AssetManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world, bounds, ctrl, input_state, player, fight = _setup_fight(dummy_assets, 420.0, 960.0)
    chest = fight.chest

    played_cues: list[str] = []
    monkeypatch.setattr(SoundBank.shared(), "play", lambda cue: played_cues.append(str(cue)) or True)

    chest.start_gem_rain()
    _advance(world, input_state, 1)
    assert str(SoundCue.RED_DISSONANCE) in played_cues

    windup_steps = round((ChestTuning.GEM_RAIN_WINDUP + 0.05) / Config.FIXED_DT)
    _advance(world, input_state, windup_steps)
    gems = [e for e in world.entities if isinstance(e, GemDecoy)]
    marks = [e for e in world.entities if isinstance(e, FloorMark)]
    assert len(gems) >= 1
    assert len(marks) >= len(gems)

    played_cues.clear()
    assert gems[0].hurtbox is not None
    assert gems[0].receive_hit(Attack(origin=gems[0].center, damage=1, source=player)) is HitResult.IGNORED
    assert str(SoundCue.DULL_HIT) in played_cues

    assert player.health is not None
    hp_before = player.health.current
    gems[0].position = Vector2(player.position)
    _advance(world, input_state, 2)
    assert player.health.current == hp_before - 1

    player.health.reset()
    chest.start_coin_volley()
    _advance(world, input_state, round(0.35 / Config.FIXED_DT))
    coins = [e for e in world.entities if isinstance(e, CoinProjectile)]
    assert len(coins) >= 1

    coin = coins[0]
    start_vy = coin.body.velocity.y if coin.body is not None else 0.0
    coin.position = Vector2(bounds.center_x, bounds.floor_y - 40)
    if coin.body is not None:
        coin.body.velocity = Vector2(180.0, 220.0)
    _advance(world, input_state, 30)
    assert coin.bounces >= 1 or start_vy != 0.0

    played_cues.clear()
    coin.position = Vector2(player.rect.right + 4, player.rect.centery - 8)
    player.facing = 1
    if coin.body is not None:
        coin.body.velocity = Vector2(-240.0, 0.0)
    _tap(ctrl, pygame.K_c, world, input_state)
    _advance(world, input_state, 4)
    assert coin.deflected
    assert str(SoundCue.DULL_HIT) in played_cues

    assert chest.health is not None
    chest_hp = chest.health.current
    chest.open_window(3.0)
    coin.position = Vector2(chest.pearl_world_position())
    _advance(world, input_state, 10)
    assert chest.health.current == chest_hp


def test_chest_phase_two_crown_and_mirror_chest(
    dummy_assets: AssetManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world, bounds, _ctrl, input_state, player, fight = _setup_fight(dummy_assets, 300.0, 1100.0)
    chest = fight.chest
    assert chest.health is not None

    chest.open_window(2.0)
    half_damage = int(chest.health.maximum * (1.0 - ChestTuning.PHASE_TWO_AT)) + 1
    res = chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=half_damage))
    assert res is HitResult.DAMAGED
    _advance(world, input_state, 4)

    assert "crown_f2" not in chest.skeleton_visual.hidden
    assert fight.phase == "fase2"
    mirrors = [e for e in world.entities if isinstance(e, MirrorChest)]
    assert len(mirrors) == 1
    mirror = mirrors[0]

    assert (chest.center.x - bounds.center_x) * (mirror.center.x - bounds.center_x) < 0

    played_cues: list[str] = []
    monkeypatch.setattr(SoundBank.shared(), "play", lambda cue: played_cues.append(str(cue)) or True)
    assert mirror.hurtbox is not None
    assert mirror.receive_hit(Attack(origin=mirror.center, damage=5, source=player)) is HitResult.IGNORED
    assert str(SoundCue.DULL_HIT) in played_cues

    pre_swap_steps = round((ChestTuning.MIRROR_SWAP_TIME - 0.05) / Config.FIXED_DT)
    _advance(world, input_state, pre_swap_steps)
    chest_x_before = chest.center.x
    mirror_x_before = mirror.center.x
    _advance(world, input_state, round(0.15 / Config.FIXED_DT))
    assert abs(chest.center.x - mirror_x_before) < 25.0
    assert abs(mirror.center.x - chest_x_before) < 25.0
    assert ChestTuning.OPEN_TIME_F2 < ChestTuning.OPEN_TIME


def test_chest_last_breath_and_victory_dissolve(dummy_assets: AssetManager) -> None:
    world, _bounds, _ctrl, input_state, _player, fight = _setup_fight(dummy_assets, 300.0, 1100.0)
    chest = fight.chest
    assert chest.health is not None

    assert fight.boss_name == "El Cofre"
    assert fight.boss_proverb == "买椟还珠"
    assert fight.regen_fraction == 0.0
    assert fight.boss_fraction == pytest.approx(1.0)

    chest.open_window(2.0)
    to_f2 = int(chest.health.maximum * 0.55)
    chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=to_f2))
    _advance(world, input_state, round((ChestTuning.PHASE2_TIME + 0.1) / Config.FIXED_DT))

    chest.open_window(2.0)
    chest.health.invulnerability.stop()
    target_hp = max(1, int(chest.health.maximum * ChestTuning.LAST_BREATH_AT))
    needed = int(chest.health.current) - target_hp
    chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=needed))
    _advance(world, input_state, round((MirrorChest.VANISH_TIME + 0.05) / Config.FIXED_DT))

    assert chest.pearl_exposed
    for hidden_part in ("crown_f2", "teeth_upper", "teeth_lower"):
        assert hidden_part in chest.skeleton_visual.hidden
    assert not any(isinstance(e, MirrorChest) and e.alive for e in world.entities)

    chest.health.invulnerability.stop()
    chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=int(chest.health.current) + 1))
    _advance(world, input_state, 10)
    assert any(isinstance(e, MistEffect) for e in world.entities)

    dissolve_steps = round((ChestTuning.DISSOLVE_TIME + 0.2) / Config.FIXED_DT)
    _advance(world, input_state, dissolve_steps)
    assert fight.cleared is True
    assert fight.boss_fraction == 0.0


def test_floor_two_level_events_and_600_step_smoke(
    dummy_assets: AssetManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    level = FloorTwoLevel(dummy_assets, input_state)
    events: list[LevelEvent] = []
    level.events.subscribe(events.append)

    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "floor-two-smoke")
    try:
        for _ in range(600):
            input_state.update()
            level.world.update(Config.FIXED_DT)

        def forbid_draw(*_args: object, **_kwargs: object) -> None:
            raise AssertionError("pygame.draw must not be called during draw")

        for fn_name in ("rect", "polygon", "line", "lines", "circle", "ellipse", "arc"):
            monkeypatch.setattr(pygame.draw, fn_name, forbid_draw)

        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
        shot: Surface = renderer.screenshot()
        assert shot.get_size() == (Config.W_WIDTH, Config.W_HEIGHT)

        level.player.position = Vector2(level.arena_entry_x + 40, level.player.position.y)
        _advance(level.world, input_state, 4)
        assert any(isinstance(e, ArenaLocked) for e in events)
        assert any(isinstance(e, CheckpointReached) for e in events)
        assert level.encounter.fight is not None
        huds = [layer for layer in level.world.hud.layers if isinstance(layer, Hud)]
        assert len(huds) == 1
        assert huds[0].boss is level.encounter.fight
        assert huds[0].resonance is level.player.controller.resonance

        fight = level.encounter.fight
        assert isinstance(fight, ChestFight)
        chest = fight.chest
        assert chest.health is not None
        chest.open_window(2.0)
        chest.receive_hit(Attack(origin=chest.pearl_world_position(), damage=int(chest.health.maximum) + 5))
        _advance(level.world, input_state, round((ChestTuning.DISSOLVE_TIME + 2.0) / Config.FIXED_DT))
        assert any(isinstance(e, LevelCompleted) for e in events)

        level2 = FloorTwoLevel(dummy_assets, input_state)
        events2: list[LevelEvent] = []
        level2.events.subscribe(events2.append)
        assert level2.player.health is not None
        level2.player.health.damage(int(level2.player.health.maximum))
        _advance(level2.world, input_state, 200)
        assert any(isinstance(e, PlayerDied) for e in events2)
    finally:
        renderer.close()


def test_chest_tuning_after_fast_combat() -> None:
    assert ChestTuning.MAX_HEALTH == 26
    assert ChestTuning.PEARL_HIT_RADIUS == 42.0
    assert (ChestTuning.OPEN_TIME, ChestTuning.OPEN_TIME_F2) == (2.0, 1.4)


def test_resonant_attack_damages_closed_pearl(dummy_assets: AssetManager) -> None:
    world, _bounds, _ctrl, input_state, player, fight = _setup_fight(dummy_assets, 400.0, 900.0)
    chest = fight.chest
    assert chest.health is not None
    _advance(world, input_state, 2)
    assert not chest.pearl_exposed
    assert chest.receive_hit(Attack(damage=2, source=player)) is HitResult.IGNORED
    result = chest.receive_hit(Attack(damage=ChestTuning.MAX_HEALTH // 10, resonant=True, source=player))
    assert result.landed
