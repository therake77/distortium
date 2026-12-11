'''El diapasón lanzado (boomerang): vuelo, golpes, arma oculta, perla del cofre, bloqueos y pasos.'''
from __future__ import annotations

import pygame
import pytest
from pygame import Vector2

from distortium.entities.base import Entity
from distortium.entities.combat import Team
from distortium.entities.health import Health
from distortium.entities.movement_event import MovementEvent
from distortium.entities.movement_state import MovementState
from distortium.entities.player import Player
from distortium.entities.player_controller import PlayerController
from distortium.entities.thrown_fork import ThrownFork
from distortium.entities.weapon import WeaponHit, WeaponPhase
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.levels.professor_clips import ProfessorClips
from distortium.levels.professor_rig import ProfessorRig
from distortium.physics.body import Body
from distortium.shared.config import Config
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from tests.support import DT, FakeVfx, FakeWorld, make_controller, step
from tests.test_boss_chest import Arena

FLOOR_Y = 19 * 32


class StageVfx(FakeVfx):
    def __init__(self, assets) -> None:
        self.assets = assets


def fake_world(assets) -> FakeWorld:
    world = FakeWorld()
    world.vfx = StageVfx(assets)
    return world


class Dummy(Entity):
    def __init__(self, x : float) -> None:
        body = Body(size=Vector2(30, 50))
        body.gravity_scale = 0.0
        super().__init__(Vector2(x, FLOOR_Y - 50), body=body, health=Health(50, 0.0), team=Team.ENEMY)


class Stage:
    '''Un mundo real con suelo plano, el profesor y, si hace falta, blancos quietos.'''

    def __init__(self, assets, sounds=None) -> None:
        grid = ["." * 48 for _ in range(19)] + ["#" * 48 for _ in range(3)]
        solid = Material.invisible(solid=True)
        self.world = World(Background([]), Ground([TileLayer(grid, {"#": solid}, 32)]), vfx=VfxLibrary(assets))
        self.input = InputState(source=lambda: [False] * 512)
        self.player = Player(Vector2(300, FLOOR_Y - Player.BODY_HEIGHT), ProfessorAppearance.load(assets), self.input,
                             sounds=sounds)
        self.world.add(self.player)
        self.events : list[MovementEvent] = []
        self.player.controller.subscribe(self.events.append)
        self.hits : list[WeaponHit] = []
        self.player.weapon.subscribe(self.hits.append)
        self.steps(3)
        self.events.clear()

    def steps(self, count : int = 1, held=(), pressed=()) -> None:
        for _ in range(count):
            self.input.held = set(held)
            self.input.pressed = set(pressed)
            self.world.update(DT)
            pressed = ()

    def throw(self) -> ThrownFork:
        self.steps(1, pressed=[Action.THROW])
        return self.forks()[0]

    def forks(self) -> list[ThrownFork]:
        return [entity for entity in self.world.entities if isinstance(entity, ThrownFork)]

    def until_caught(self, limit : float = 3.0) -> float:
        elapsed = 0.0
        while MovementEvent.CAUGHT not in self.events and elapsed < limit:
            self.steps(1)
            elapsed += DT
        return elapsed


# ---------------------------------------------------------------------- vuelo

def test_comes_back_to_the_hand_within_a_second(assets):
    stage = Stage(assets)
    stage.throw()
    elapsed = stage.until_caught()
    assert MovementEvent.CAUGHT in stage.events
    assert elapsed <= Config.THROW_MAX_FLIGHT + DT
    assert not stage.player.controller.fork_out
    assert stage.forks() == []


def test_flies_the_full_range_then_returns(assets):
    stage = Stage(assets)
    start = stage.player.center.x
    fork = stage.throw()
    farthest = 0.0
    while fork.alive:
        stage.steps(1)
        farthest = max(farthest, fork.position.x - start)
    assert Config.THROW_RANGE * 0.9 <= farthest <= Config.THROW_RANGE + 40


def test_returns_in_time_even_if_the_professor_runs_away(assets):
    stage = Stage(assets)
    stage.throw()
    elapsed = 0.0
    while MovementEvent.CAUGHT not in stage.events and elapsed < 3.0:
        stage.steps(1, held=[Action.LEFT])
        elapsed += DT
    assert MovementEvent.CAUGHT in stage.events
    assert elapsed <= Config.THROW_MAX_FLIGHT + DT


def test_weapon_stays_hidden_while_it_flies(assets):
    stage = Stage(assets)
    hidden = stage.player.visual.hidden
    assert ProfessorRig.WEAPON not in hidden
    stage.throw()
    stage.steps(5)
    assert ProfessorRig.WEAPON in hidden and ProfessorRig.WEAPON_HAND in hidden
    stage.until_caught()
    stage.steps(2)
    assert ProfessorRig.WEAPON not in hidden
    assert ProfessorRig.WEAPON_HAND in hidden


def test_throw_pose_and_events(assets):
    stage = Stage(assets)
    stage.throw()
    assert stage.player.state == MovementState.THROW
    assert stage.events == [MovementEvent.THROWN]
    stage.until_caught()
    assert stage.events == [MovementEvent.THROWN, MovementEvent.CAUGHT]


# ---------------------------------------------------------------------- golpes

def test_hits_each_target_once_per_leg(assets):
    stage = Stage(assets)
    dummy = Dummy(stage.player.center.x + 200)
    stage.world.add(dummy)
    stage.throw()
    stage.until_caught()
    assert dummy.health.current == 50 - 2 * Config.THROW_DAMAGE
    mine = [hit for hit in stage.hits if hit.move.name == "throw"]
    assert len(mine) == 2
    assert all(hit.target is dummy and hit.result.landed and hit.attacker is stage.player for hit in mine)


def test_target_out_of_range_is_not_hit(assets):
    stage = Stage(assets)
    dummy = Dummy(stage.player.center.x + Config.THROW_RANGE + 120)
    stage.world.add(dummy)
    stage.throw()
    stage.until_caught()
    assert dummy.health.current == 50


def test_feeds_resonance_and_harmony(assets):
    stage = Stage(assets)
    controller = stage.player.controller
    stage.world.add(Dummy(stage.player.center.x + 200))
    assert controller.harmony.value == 0 and controller.resonance.chain == 0
    stage.throw()
    stage.until_caught()
    assert controller.harmony.value == pytest.approx(2 * Config.HARMONY_PER_HIT)
    assert controller.resonance.chain == 2


def test_attack_carries_the_fork_as_source_and_origin(assets):
    stage = Stage(assets)
    fork = stage.throw()
    attack = fork.strike.build_attack()
    assert attack.source is fork
    assert attack.origin == fork.center
    assert attack.damage == Config.THROW_DAMAGE


def chest_arena(assets):
    arena = Arena(assets, 400, 760)
    arena.steps(2)
    arena.tap(pygame.K_f)
    fork = arena.player.controller.fork
    assert fork is not None
    return arena, arena.chest, fork


def test_fork_over_the_chest_body_but_off_the_pearl_does_no_damage(assets):
    arena, chest, fork = chest_arena(assets)
    chest.open_window(10.0)
    arena.steps(2)
    assert chest.pearl_exposed
    start = chest.health.current
    fork.position = Vector2(chest.rect.centerx, chest.rect.bottom - 4)
    assert fork.area.colliderect(chest.rect) and not fork.area.colliderect(chest.pearl_rect())
    fork.strike_here()
    assert chest.health.current == start


def test_fork_over_the_pearl_damages_the_chest(assets):
    arena, chest, fork = chest_arena(assets)
    chest.open_window(10.0)
    arena.steps(2)
    start = chest.health.current
    fork.position = Vector2(chest.pearl_point())
    fork.strike_here()
    assert chest.health.current == start - Config.THROW_DAMAGE


def test_closed_chest_ignores_the_fork(assets):
    _arena, chest, fork = chest_arena(assets)
    assert not chest.pearl_exposed
    start = chest.health.current
    fork.position = Vector2(chest.rect.center)
    fork.strike_here()
    assert chest.health.current == start


# ---------------------------------------------------------------------- controlador

def test_throw_sets_fork_out_and_adds_the_fork(assets):
    inp, ctrl, _body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    events = []
    ctrl.subscribe(events.append)
    step(inp, entity, world, pressed=[Action.THROW])
    assert ctrl.fork_out
    assert [type(added) for added in world.added] == [ThrownFork]
    assert events == [MovementEvent.THROWN]
    assert entity.state == MovementState.THROW


def test_cannot_throw_twice_while_it_is_out(assets):
    inp, _ctrl, _body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    step(inp, entity, world, pressed=[Action.THROW])
    for _ in range(10):
        step(inp, entity, world, pressed=[Action.THROW])
    assert len(world.added) == 1


def test_combo_parry_and_wave_are_blocked_while_it_is_out(assets):
    inp, ctrl, _body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    step(inp, entity, world, pressed=[Action.THROW])
    step(inp, entity, world, pressed=[Action.ATTACK])
    assert not ctrl.weapon.busy and not ctrl.buffers.pending(Action.ATTACK)
    step(inp, entity, world, pressed=[Action.PARRY])
    assert not ctrl.parry.busy and not ctrl.buffers.pending(Action.PARRY)
    for _ in range(int(0.6 / DT)):
        step(inp, entity, world, held=[Action.ATTACK])
        assert not ctrl.charge.busy and not ctrl.weapon.busy


def test_dash_is_still_available_while_it_is_out(assets):
    inp, ctrl, _body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    step(inp, entity, world, pressed=[Action.THROW])
    step(inp, entity, world, held=[Action.RIGHT], pressed=[Action.DASH])
    assert ctrl.dash.active and ctrl.fork_out


def test_taking_damage_does_not_cancel_the_boomerang(assets):
    inp, ctrl, body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    step(inp, entity, world, pressed=[Action.THROW])
    ctrl.push(body, Vector2(-200, 0), 0.2)
    step(inp, entity, world)
    assert ctrl.fork_out and ctrl.fork.alive


def test_reset_recalls_the_fork(assets):
    inp, ctrl, _body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    step(inp, entity, world, pressed=[Action.THROW])
    fork = ctrl.fork
    ctrl.reset()
    assert not ctrl.fork_out and not fork.alive and ctrl.fork is None


def test_cooldown_after_catching_it(assets):
    stage = Stage(assets)
    stage.throw()
    stage.until_caught()
    stage.steps(1, pressed=[Action.THROW])
    stage.steps(int(Config.THROW_BUFFER / DT) + 2)
    assert stage.forks() == [] and not stage.player.controller.fork_out
    stage.steps(int(Config.THROW_COOLDOWN / DT))
    stage.steps(1, pressed=[Action.THROW])
    assert len(stage.forks()) == 1


def test_swing_in_recovery_is_cut_by_the_throw(assets):
    inp, ctrl, _body, entity, world = make_controller()
    world.vfx = StageVfx(assets)
    ctrl.weapon.start("sweep")
    ctrl.weapon.phase = WeaponPhase.RECOVERY
    step(inp, entity, world, pressed=[Action.THROW])
    assert ctrl.fork_out and not ctrl.weapon.busy


# ---------------------------------------------------------------------- pasos

def run_right(steps : int):
    inp, ctrl, _body, entity, world = make_controller()
    events = []
    ctrl.subscribe(events.append)
    x0 = entity.position.x
    for _ in range(steps):
        step(inp, entity, world, held=[Action.RIGHT])
    return events, entity.position.x - x0


def test_steps_every_step_distance_while_running():
    events, travelled = run_right(int(2.0 / DT))
    stepped = events.count(MovementEvent.STEPPED)
    assert stepped == int(travelled // Config.STEP_DISTANCE)
    assert stepped >= 3


def test_no_steps_standing_or_in_the_air():
    inp, ctrl, body, entity, world = make_controller()
    events = []
    ctrl.subscribe(events.append)
    for _ in range(int(1.0 / DT)):
        step(inp, entity, world)
    body.contacts.down = False
    for _ in range(int(1.0 / DT)):
        step(inp, entity, world, held=[Action.RIGHT])
    assert MovementEvent.STEPPED not in events


def test_throw_has_its_own_clip():
    clips = ProfessorClips.all()
    clip = clips[MovementState.THROW]
    assert not clip.loop
    assert clip.duration == pytest.approx(PlayerController.THROW_POSE)
    assert clip.duration == pytest.approx(ProfessorClips.THROW_END)
