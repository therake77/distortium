from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from typing import cast

import pygame
import pytest
from pygame import Surface, Vector2

from distortium.audio.sound_bank import SoundBank
from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.entities.appearance import SheetAppearance
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Team
from distortium.entities.combo import ComboChain
from distortium.entities.effects import RingEffect
from distortium.entities.health import Health
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import ParryEvent
from distortium.entities.player import Player
from distortium.entities.resonance import Resonance
from distortium.entities.sound_wave import SoundWave, WaveTier
from distortium.entities.weapon import WeaponHit, WeaponPhase
from distortium.input.input_state import InputState
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.physics.body import Body
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.shared.graphics import Graphic
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


@pytest.fixture
def dummy_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[AssetManager]:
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


def _make_world(assets: AssetManager) -> World:
    mat = Material.invisible(solid=True)
    grid = ["." * 40 if y < 12 else "#" * 40 for y in range(14)]
    return World(Background([]), Ground([TileLayer(grid, {"#": mat}, 32)]), vfx=VfxLibrary(assets))


def _make_dummy_appearance() -> SheetAppearance:
    surf = Surface((24, 54), pygame.SRCALPHA)
    surf.fill((220, 220, 220, 255))
    graphic = Graphic.from_frames([surf])
    return SheetAppearance({
        state: graphic
        for state in (
            MovementState.IDLE,
            MovementState.RUN,
            MovementState.JUMP,
            MovementState.FALL,
            MovementState.ATTACK,
            MovementState.PARRY,
        )
    })


class _DummyTarget(Entity):
    stunned_for: float | None

    def __init__(self, position: Vector2, health: int = 20, size: tuple[int, int] = (32, 54)) -> None:
        super().__init__(
            position,
            body=Body(size=Vector2(size), gravity_scale=0.0),
            health=Health(health, invulnerability=0.0),
            team=Team.ENEMY,
        )
        self.stunned_for = None

    def stun(self, duration: float) -> None:
        self.stunned_for = duration


class _CancelWaveProj(Entity):
    cancelled: bool = False

    def __init__(self, position: Vector2) -> None:
        super().__init__(position, body=Body(size=Vector2(20, 20), gravity_scale=0.0), team=Team.ENEMY)

    def cancel_by_wave(self, wave: SoundWave, world: World) -> None:
        self.cancelled = True
        self.kill()


class _DeflectWaveProj(Entity):
    cancelled: bool = False

    def __init__(self, position: Vector2) -> None:
        super().__init__(position, body=Body(size=Vector2(20, 20), gravity_scale=0.0), team=Team.ENEMY)

    def deflects_wave(self, wave: SoundWave, world: World) -> None:
        self.cancelled = True
        self.kill()


def _advance(world: World, input_state: InputState, steps: int = 1, dt: float = Config.FIXED_DT) -> None:
    for _ in range(steps):
        input_state.update()
        world.update(dt)


def _tap(ctrl: _ControlledInput, key: int, world: World, input_state: InputState) -> None:
    ctrl.keys.add(key)
    _advance(world, input_state, 1)
    ctrl.keys.discard(key)


def test_combo_chain_progression_damages_and_reset_timer() -> None:
    chain = ComboChain()
    assert chain.step == 0
    assert Config.COMBO_DAMAGES == (1, 1, 1, 2)
    assert Config.COMBO_RESET_TIME == pytest.approx(0.35)

    for idx, expected_move in enumerate(("combo_1", "combo_2", "combo_3", "combo_4"), start=1):
        assert chain.advance() == expected_move
        assert chain.step == idx
        assert chain.damage == Config.COMBO_DAMAGES[idx - 1]
        chain.update(0.5)
        assert chain.step == idx
        chain.on_move_finished()
        if idx < 4:
            chain.update(0.20)
            assert chain.step == idx

    assert chain.step == 0
    assert chain.advance() == "combo_1"
    chain.on_move_finished()
    chain.update(0.36)
    assert chain.step == 0
    assert chain.advance() == "combo_1"


def test_player_combo_moves_and_vertical_pogo_preserved(dummy_env: AssetManager) -> None:
    world = _make_world(dummy_env)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(Vector2(200, 330), _make_dummy_appearance(), input_state)
    target = _DummyTarget(Vector2(245, 330), health=20)
    world.add(player)
    world.add(target)
    _advance(world, input_state, 20)
    assert target.health is not None

    moves: list[str] = []
    damages: list[int] = []
    for _ in range(4):
        _tap(ctrl, pygame.K_x, world, input_state)
        assert player.weapon.current is not None
        moves.append(player.weapon.current.name)
        damages.append(player.weapon.current.damage)
        while player.weapon.busy:
            _advance(world, input_state, 1)
        _advance(world, input_state, 2)

    assert moves == ["combo_1", "combo_2", "combo_3", "combo_4"]
    assert damages == [1, 1, 1, 2]
    assert target.health.current == 15

    ctrl.keys.add(pygame.K_UP)
    _tap(ctrl, pygame.K_x, world, input_state)
    ctrl.keys.discard(pygame.K_UP)
    assert player.weapon.current is not None and player.weapon.current.name == "thrust_up"
    while player.weapon.busy:
        _advance(world, input_state, 1)

    player.position = Vector2(245, 275)
    assert player.body is not None
    player.body.contacts.down = False
    player.body.velocity.y = 10.0
    ctrl.keys.add(pygame.K_DOWN)
    _tap(ctrl, pygame.K_x, world, input_state)
    ctrl.keys.discard(pygame.K_DOWN)
    assert player.weapon.current is not None and player.weapon.current.name == "thrust_down"
    for _ in range(25):
        _advance(world, input_state, 1)
        if player.body.velocity.y < -100.0:
            break
    assert player.body.velocity.y <= -Config.WEAPON_POGO_SPEED + 50.0


def test_parry_priority_cancels_windup_recovery_charge_and_buffers_active(dummy_env: AssetManager) -> None:
    world = _make_world(dummy_env)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(Vector2(200, 330), _make_dummy_appearance(), input_state)
    world.add(player)
    _advance(world, input_state, 20)

    _tap(ctrl, pygame.K_x, world, input_state)
    assert player.weapon.phase == WeaponPhase.WINDUP
    _tap(ctrl, pygame.K_c, world, input_state)
    assert not player.weapon.busy
    assert player.parry.busy and player.state == MovementState.PARRY

    while player.parry.busy:
        _advance(world, input_state, 1)

    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.phase == WeaponPhase.WINDUP:
        _advance(world, input_state, 1)
    assert player.weapon.phase == WeaponPhase.ACTIVE
    _tap(ctrl, pygame.K_c, world, input_state)
    assert player.weapon.phase == WeaponPhase.ACTIVE
    assert not player.parry.busy and player.controller.parry_buffer.active

    while player.weapon.phase == WeaponPhase.ACTIVE:
        _advance(world, input_state, 1)
    assert not player.weapon.busy and player.parry.busy

    while player.parry.busy:
        _advance(world, input_state, 1)

    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.phase != WeaponPhase.RECOVERY:
        _advance(world, input_state, 1)
    _tap(ctrl, pygame.K_c, world, input_state)
    assert not player.weapon.busy and player.parry.busy

    while player.parry.busy:
        _advance(world, input_state, 1)

    ctrl.keys.add(pygame.K_x)
    while player.state != MovementState.CARGA_ONDA:
        _advance(world, input_state, 1)
    _tap(ctrl, pygame.K_c, world, input_state)
    ctrl.keys.discard(pygame.K_x)
    assert not player.controller.charging_wave and player.parry.busy


def test_parry_feedback_observer_spawns_flash_freezes_shakes_and_chimes(
    dummy_env: AssetManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = _make_world(dummy_env)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(Vector2(200, 330), _make_dummy_appearance(), input_state)
    world.add(player)
    _advance(world, input_state, 15)

    played_cues: list[str] = []
    played_notes: list[tuple[int, ...]] = []
    bank = SoundBank.shared()
    monkeypatch.setattr(bank, "play", lambda cue: played_cues.append(str(cue)) or True)
    monkeypatch.setattr(bank, "play_note", lambda *notes: played_notes.append(notes) or True)
    events: list[ParryEvent] = []
    player.parry.subscribe(events.append)

    _tap(ctrl, pygame.K_c, world, input_state)
    result = player.receive_hit(Attack(origin=Vector2(280, 350), damage=1, parryable=True))
    assert result == HitResult.PARRIED
    assert ParryEvent.SUCCEEDED in events
    assert world.frozen > 0.0 and world.take_trauma() > 0.0
    assert any(isinstance(e, RingEffect) for e in world.entities)
    assert "golden_chime" in played_cues and len(played_notes) >= 1
    assert player.weapon.bonus == Config.PARRY_BONUS_DAMAGE


def test_four_note_resonance_tuned_state_and_weapon_glow(
    dummy_env: AssetManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Config.RESONANCE_HITS == 4
    assert Config.RESONANCE_TUNED_DURATION == pytest.approx(4.0)
    assert Resonance.NOTES == (0, 2, 4, 7)

    world = _make_world(dummy_env)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(Vector2(200, 330), ProfessorAppearance.load(dummy_env, "skeleton"), input_state)
    target = _DummyTarget(Vector2(245, 330), health=40)
    world.add(player)
    world.add(target)

    played: list[tuple[int, ...]] = []
    monkeypatch.setattr(player.controller.resonance.synth, "play", lambda *notes: played.append(notes))
    _advance(world, input_state, 20)

    for step_idx in range(4):
        _tap(ctrl, pygame.K_x, world, input_state)
        while player.weapon.busy:
            _advance(world, input_state, 1)
        if step_idx < 3:
            assert player.resonance_step == step_idx + 1 and not player.tuned

    assert played[:4] == [(0,), (2,), (4,), (7,)]
    assert Resonance.CHORD in played
    assert player.tuned and player.weapon.tuned

    _tap(ctrl, pygame.K_x, world, input_state)
    assert player.visual is not None and "weapon_glow" not in player.visual.hidden
    while player.weapon.busy:
        _advance(world, input_state, 1)

    _advance(world, input_state, 490)
    assert not player.tuned and not player.weapon.tuned


def test_sound_wave_cone_filter_cancels_whispers_and_tiers(dummy_env: AssetManager) -> None:
    world = _make_world(dummy_env)
    inside = _DummyTarget(Vector2(340, 300), health=10, size=(24, 24))
    edge_inside = _DummyTarget(Vector2(340, 240), health=10, size=(24, 24))
    outside_45 = _DummyTarget(Vector2(240, 160), health=10, size=(24, 24))
    outside_back = _DummyTarget(Vector2(80, 300), health=10, size=(24, 24))
    proj_a = _CancelWaveProj(Vector2(280, 300))
    proj_b = _DeflectWaveProj(Vector2(290, 290))
    proj_out = _CancelWaveProj(Vector2(200, 140))
    whisper_target = _DummyTarget(Vector2(450, 312), health=10)
    whisper = WhisperWave(world.vfx, Vector2(260, 312), whisper_target)

    for entity in (inside, edge_inside, outside_45, outside_back, proj_a, proj_b, proj_out, whisper):
        world.add(entity)

    wave = SoundWave(world.vfx, Vector2(200, 312), Vector2(1, 0), WaveTier.FULL)
    assert wave.wavefront_count == 7
    world.add(wave)
    for _ in range(120):
        world.update(Config.FIXED_DT)

    assert inside.health is not None and inside.health.current == 8
    assert edge_inside.health is not None and edge_inside.health.current == 8
    assert outside_45.health is not None and outside_45.health.current == 10
    assert outside_back.health is not None and outside_back.health.current == 10
    assert proj_a.cancelled and proj_b.cancelled and not proj_out.cancelled
    assert not whisper.alive

    renderer = RendererFactory.create("pygame", 640, 360, "wave-draw-test")
    try:
        wave2 = SoundWave(world.vfx, Vector2(200, 300), Vector2(1, 0), WaveTier.TUNED)
        assert wave2.wavefront_count == 9
        wave2.update(0.15, world)
        renderer.begin_frame((0, 0, 0))
        wave2.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
    finally:
        renderer.close()


def test_player_wave_charge_cancel_short_full_tuned_walk_and_aim(dummy_env: AssetManager) -> None:
    world = _make_world(dummy_env)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(Vector2(200, 330), _make_dummy_appearance(), input_state)
    boss = _DummyTarget(Vector2(360, 310), health=20, size=(60, 80))
    world.add(player)
    world.add(boss)
    _advance(world, input_state, 20)
    assert player.body is not None and boss.health is not None

    ctrl.keys.add(pygame.K_x)
    while player.state != MovementState.CARGA_ONDA:
        _advance(world, input_state, 1)
    ctrl.keys.add(pygame.K_RIGHT)
    _advance(world, input_state, 15)
    assert player.body.velocity.x == pytest.approx(Config.PLAYER_RUN_SPEED * Config.WAVE_CHARGE_MOVE_FACTOR, abs=8.0)
    ctrl.keys.discard(pygame.K_RIGHT)
    ctrl.keys.discard(pygame.K_x)
    _advance(world, input_state, 1)
    assert not any(isinstance(e, SoundWave) for e in world.entities)
    assert player.wave_charge_fraction == 0.0

    for hold_steps, expected_tier, expected_fronts, expected_hp in (
        (48, WaveTier.SHORT, 5, 19),
        (115, WaveTier.FULL, 7, 17),
    ):
        ctrl.keys.add(pygame.K_x)
        while player.state != MovementState.CARGA_ONDA:
            _advance(world, input_state, 1)
        _advance(world, input_state, hold_steps)
        ctrl.keys.discard(pygame.K_x)
        _advance(world, input_state, 1)
        waves = [e for e in world.entities if isinstance(e, SoundWave)]
        assert len(waves) == 1
        assert waves[0].tier == expected_tier and waves[0].wavefront_count == expected_fronts
        while any(isinstance(e, SoundWave) for e in world.entities):
            _advance(world, input_state, 1)
        assert boss.health.current == expected_hp

    player.controller.resonance.tuned_timer.start(Config.RESONANCE_TUNED_DURATION)
    player.weapon.tuned = True
    input_state.set_aim(Vector2(player.center.x + 200, player.center.y))
    ctrl.keys.add(pygame.K_x)
    while player.state != MovementState.CARGA_ONDA:
        _advance(world, input_state, 1)
    _advance(world, input_state, 2)
    ctrl.keys.discard(pygame.K_x)
    _advance(world, input_state, 1)
    waves = [e for e in world.entities if isinstance(e, SoundWave)]
    assert len(waves) == 1 and waves[0].tier == WaveTier.TUNED and waves[0].wavefront_count == 9
    assert not player.tuned and not player.weapon.tuned
    _advance(world, input_state, 90)
    assert boss.health.current == 14
    assert boss.stunned_for == pytest.approx(Config.WAVE_TUNED_STUN)


def _kit_scene(assets: AssetManager) -> tuple[World, _ControlledInput, InputState, Player]:
    world = _make_world(assets)
    ctrl = _ControlledInput()
    input_state = InputState(source=cast("Callable[[], Sequence[bool]]", ctrl.key_source))
    player = Player(Vector2(200, 330), _make_dummy_appearance(), input_state)
    world.add(player)
    _advance(world, input_state, 20)
    return world, ctrl, input_state, player


def test_player_has_seven_health() -> None:
    assert Config.PLAYER_MAX_HEALTH == 7


def test_dodge_grants_iframes_without_blink_then_cooldown(dummy_env: AssetManager) -> None:
    world, ctrl, input_state, player = _kit_scene(dummy_env)
    assert player.health is not None
    _tap(ctrl, pygame.K_v, world, input_state)
    assert player.health.guard.active
    assert not player.health.invulnerability.active
    assert not player.health.damage(1)
    assert player.state == MovementState.DODGE
    _advance(world, input_state, round(Config.DODGE_IFRAMES / Config.FIXED_DT) + 2)
    assert not player.health.guard.active
    assert player.health.damage(1)
    _tap(ctrl, pygame.K_v, world, input_state)
    assert not player.health.guard.active
    _advance(world, input_state, round(Config.DODGE_COOLDOWN / Config.FIXED_DT))
    player.health.invulnerability.stop()
    _tap(ctrl, pygame.K_v, world, input_state)
    assert player.health.guard.active


def test_dodge_cancels_weapon_recovery_and_blocks_second_air_dodge(dummy_env: AssetManager) -> None:
    world, ctrl, input_state, player = _kit_scene(dummy_env)
    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.phase != WeaponPhase.RECOVERY:
        _advance(world, input_state, 1)
    _tap(ctrl, pygame.K_v, world, input_state)
    assert not player.weapon.busy
    assert player.controller.dodge.active
    controller = player.controller
    controller.dodge.reset()
    assert controller.dodge.start(1, grounded=False)
    controller.dodge.duration.stop()
    controller.dodge.cooldown.stop()
    assert not controller.dodge.start(1, grounded=False)
    controller.dodge.update(0.0, grounded=True)
    assert controller.dodge.start(1, grounded=False)


def test_successful_parry_heals_one_and_caps_at_maximum(dummy_env: AssetManager) -> None:
    _world, _ctrl, _input, player = _kit_scene(dummy_env)
    assert player.health is not None
    player.health.set(3)
    player.parry.start()
    attack = Attack(origin=Vector2(player.center.x + 40, player.center.y), damage=1)
    assert player.parry.try_deflect(attack, player)
    assert player.health.current == 3 + Config.PARRY_HEAL
    player.health.set(player.health.maximum)
    player.parry.recovery.stop()
    player.parry.start()
    assert player.parry.try_deflect(attack, player)
    assert player.health.current == player.health.maximum


def test_tuned_melee_doubles_next_hit_only(dummy_env: AssetManager) -> None:
    world, ctrl, input_state, player = _kit_scene(dummy_env)
    target = _DummyTarget(Vector2(245, 330), health=20)
    world.add(target)
    assert target.health is not None
    player.weapon.melee_boost = True
    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.busy:
        _advance(world, input_state, 1)
    assert target.health.current == 20 - Config.COMBO_DAMAGES[0] * Config.TUNED_MELEE_MULTIPLIER
    assert not player.weapon.melee_boost
    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.busy:
        _advance(world, input_state, 1)
    assert target.health.current == 20 - 2 - Config.COMBO_DAMAGES[1]


def test_fourth_note_arms_melee_boost(dummy_env: AssetManager) -> None:
    world, _ctrl, _input, player = _kit_scene(dummy_env)
    player.controller.resonance.chain = Config.RESONANCE_HITS - 1
    target = _DummyTarget(Vector2(245, 330))
    world.add(target)
    real = WeaponHit(player.weapon.moves["thrust"], player, target, HitResult.DAMAGED, Vector2(target.center), world)
    player.controller.resonance._on_hit(real)
    assert player.weapon.tuned and player.weapon.melee_boost


def test_perfect_chord_requires_full_harmony_and_hits_stuns_clears_projectiles(dummy_env: AssetManager) -> None:
    world, ctrl, input_state, player = _kit_scene(dummy_env)
    target = _DummyTarget(Vector2(300, 330), health=20)
    far = _DummyTarget(Vector2(900, 330), health=20)
    projectile = _CancelWaveProj(Vector2(320, 340))
    for entity in (target, far, projectile):
        world.add(entity)
    harmony = player.controller.harmony
    assert harmony is not None and target.health is not None and far.health is not None and player.health is not None
    _tap(ctrl, pygame.K_e, world, input_state)
    assert target.health.current == 20
    _advance(world, input_state, 1)
    harmony.add(Config.HARMONY_MAX)
    assert player.harmony_fraction == 1.0
    _tap(ctrl, pygame.K_e, world, input_state)
    _advance(world, input_state, 2)
    assert target.health.current == 20 - Config.CHORD_DAMAGE
    assert target.stunned_for == Config.CHORD_STUN
    assert far.health.current == 20
    assert projectile.cancelled
    assert harmony.value == 0.0
    assert player.health.guard.active
    assert not player.health.damage(1)


def test_harmony_fills_from_hits_parry_and_damage(dummy_env: AssetManager) -> None:
    _world, _ctrl, _input, player = _kit_scene(dummy_env)
    harmony = player.controller.harmony
    assert harmony is not None and player.health is not None
    player.health.damage(1)
    assert harmony.value == Config.HARMONY_PER_HURT
    player.parry.start()
    player.parry.try_deflect(Attack(origin=Vector2(player.center.x + 40, player.center.y)), player)
    assert harmony.value == Config.HARMONY_PER_HURT + Config.HARMONY_PER_PARRY


def test_attack_pressed_during_recovery_is_buffered(dummy_env: AssetManager) -> None:
    world, ctrl, input_state, player = _kit_scene(dummy_env)
    _tap(ctrl, pygame.K_x, world, input_state)
    while player.weapon.phase != WeaponPhase.RECOVERY:
        _advance(world, input_state, 1)
    _tap(ctrl, pygame.K_x, world, input_state)
    started = False
    for _ in range(round(Config.ATTACK_BUFFER_TIME / Config.FIXED_DT) + 4):
        _advance(world, input_state, 1)
        if player.weapon.current is not None and player.weapon.current.name == "combo_2" and player.weapon.busy:
            started = True
            break
    assert started
