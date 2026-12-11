'''El dash: paso corto sin invulnerabilidad, espera, buffer, qué cancela y qué lo bloquea.'''
from pygame import Vector2

from distortium.entities.movement_state import MovementState
from distortium.entities.weapon import WeaponPhase
from distortium.input.action import Action
from distortium.shared.config import Config
from tests.support import DT, make_controller, step


def run_until_done(inp, ctrl, entity, world, limit=120):
    for _ in range(limit):
        if not ctrl.dash.active:
            return
        step(inp, entity, world)


def test_backstep_distance_and_facing():
    inp, ctrl, body, entity, world = make_controller()
    x0 = entity.position.x
    step(inp, entity, world, pressed=[Action.DASH])
    assert ctrl.dash.active
    assert entity.state == MovementState.DASH
    assert len(world.added) == 1                    # la niebla al arrancar
    run_until_done(inp, ctrl, entity, world)
    distance = x0 - entity.position.x
    assert 90 <= distance <= 110
    assert entity.facing == 1                       # paso atrás sin girarse
    assert abs(body.velocity.x) <= Config.PLAYER_RUN_SPEED
    for _ in range(60):
        step(inp, entity, world)
    assert (x0 - entity.position.x) - distance < 20  # casi no desliza después


def test_direction_follows_the_arrows():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, held=[Action.RIGHT], pressed=[Action.DASH])
    assert body.velocity.x > 0


def test_cooldown_between_dashes():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    run_until_done(inp, ctrl, entity, world)
    step(inp, entity, world, pressed=[Action.DASH])
    assert not ctrl.dash.active
    t = 0.0
    while not ctrl.dash.active and t < 1.0:
        step(inp, entity, world, pressed=[Action.DASH] if int(t / DT) % 5 == 0 else ())
        t += DT
    assert ctrl.dash.active
    assert abs(t - Config.PLAYER_DASH_COOLDOWN) < 0.06


def test_buffered_during_windup_and_cancels_the_hit():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.ATTACK])
    assert ctrl.weapon.phase == WeaponPhase.WINDUP
    step(inp, entity, world, pressed=[Action.DASH])
    assert not ctrl.dash.active                     # el golpe todavía sale: espera
    for _ in range(60):
        if ctrl.dash.active:
            break
        step(inp, entity, world)
    assert ctrl.dash.active
    assert not ctrl.weapon.busy


def test_buffer_covers_the_slam():
    inp, ctrl, body, entity, world = make_controller()
    ctrl.weapon.start("slam")
    step(inp, entity, world, pressed=[Action.DASH])
    for _ in range(60):
        if ctrl.dash.active:
            break
        step(inp, entity, world)
    assert ctrl.dash.active


def test_expired_buffer_does_not_fire_late():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    run_until_done(inp, ctrl, entity, world)
    step(inp, entity, world, pressed=[Action.DASH])        # apretado al empezar la espera
    for _ in range(80):
        step(inp, entity, world)
    assert not ctrl.dash.active


def test_cancels_the_recovery():
    inp, ctrl, body, entity, world = make_controller()
    ctrl.weapon.start("sweep")
    while ctrl.weapon.phase != WeaponPhase.RECOVERY:
        step(inp, entity, world)
    step(inp, entity, world, pressed=[Action.DASH])
    assert ctrl.dash.active and not ctrl.weapon.busy


def test_attack_pressed_during_the_dash_comes_out_after():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    step(inp, entity, world, pressed=[Action.ATTACK])
    assert not ctrl.weapon.busy
    run_until_done(inp, ctrl, entity, world)
    step(inp, entity, world)
    assert ctrl.weapon.busy


def test_parry_blocks_the_dash_and_is_remembered_during_it():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.PARRY])
    step(inp, entity, world, pressed=[Action.DASH])
    assert not ctrl.dash.active
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    step(inp, entity, world, pressed=[Action.PARRY])
    assert not ctrl.parry.busy
    for _ in range(30):
        if ctrl.parry.busy:
            break
        step(inp, entity, world)
    assert ctrl.parry.busy and not ctrl.dash.active


def test_push_cuts_and_blocks_the_dash():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    ctrl.push(body, Vector2(300, 0), 0.2)
    assert not ctrl.dash.active
    step(inp, entity, world, pressed=[Action.DASH])
    assert not ctrl.dash.active


def test_one_air_dash_without_falling():
    inp, ctrl, body, entity, world = make_controller()
    body.contacts.down = False
    ctrl.air_dashes = 1
    body.velocity.y = 300
    step(inp, entity, world, pressed=[Action.DASH])
    assert ctrl.dash.active and ctrl.air_dashes == 0
    assert body.velocity.y == 0 and body.gravity_scale == 0
    run_until_done(inp, ctrl, entity, world)
    assert body.gravity_scale > 0
    for _ in range(int(1.0 / DT)):                  # pasan la espera y el buffer
        step(inp, entity, world)
    step(inp, entity, world, pressed=[Action.DASH])
    assert not ctrl.dash.active                     # sin dashes de aire
    body.contacts.down = True
    for _ in range(int(0.5 / DT)):
        step(inp, entity, world)
    assert ctrl.air_dashes == Config.PLAYER_AIR_DASHES


def test_walls_block_and_cut_the_dash():
    inp, ctrl, body, entity, world = make_controller()
    body.contacts.left = True
    step(inp, entity, world, pressed=[Action.DASH])
    assert not ctrl.dash.active
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    body.contacts.left = True
    step(inp, entity, world)
    assert not ctrl.dash.active


def test_reset_clears_the_dash():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.DASH])
    ctrl.reset()
    assert not ctrl.dash.active
    step(inp, entity, world, pressed=[Action.DASH])
    assert ctrl.dash.active                         # sin espera pendiente
