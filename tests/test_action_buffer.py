'''ActionBuffer y el hueco de la recuperación del parry: un ataque apretado ahí ya no se pierde.'''
from pygame import Vector2

from distortium.entities.action_buffer import ActionBuffer
from distortium.entities.attack import Attack
from distortium.input.action import Action
from distortium.shared.config import Config
from tests.support import DT, make_controller, step


def test_press_pending_consume_and_expire():
    buffers = ActionBuffer({Action.ATTACK: 0.3, Action.PARRY: 0.15})
    assert not buffers.pending(Action.ATTACK)
    buffers.press(Action.ATTACK)
    assert buffers.pending(Action.ATTACK) and not buffers.pending(Action.PARRY)
    buffers.update(0.2)
    assert buffers.pending(Action.ATTACK)
    buffers.update(0.11)
    assert not buffers.pending(Action.ATTACK)       # pasada su ventana se olvida
    buffers.press(Action.PARRY)
    buffers.consume(Action.PARRY)
    assert not buffers.pending(Action.PARRY)


def test_windows_come_from_config():
    buffers = ActionBuffer.from_config()
    assert buffers.window(Action.ATTACK) == Config.WEAPON_BUFFER
    assert buffers.window(Action.PARRY) == Config.PARRY_BUFFER
    assert buffers.window(Action.DASH) == Config.PLAYER_DASH_BUFFER
    assert buffers.window(Action.CHORD) == Config.CHORD_BUFFER


def test_clear_forgets_everything():
    buffers = ActionBuffer.from_config()
    for action in (Action.ATTACK, Action.PARRY, Action.DASH, Action.CHORD):
        buffers.press(action)
    buffers.clear()
    assert not any(buffers.pending(a) for a in (Action.ATTACK, Action.PARRY, Action.DASH, Action.CHORD))


def _parry_succeeds(inp, ctrl, entity, world):
    step(inp, entity, world, pressed=[Action.PARRY])
    assert ctrl.parry.window.active
    attack = Attack(origin=entity.center + Vector2(80, 0), damage=1)
    assert ctrl.parry.try_deflect(attack, entity)
    assert ctrl.parry.busy                              # recuperación corta del parry exitoso


def test_attack_pressed_during_the_parry_recovery_comes_out():
    inp, ctrl, body, entity, world = make_controller()
    _parry_succeeds(inp, ctrl, entity, world)
    step(inp, entity, world, pressed=[Action.ATTACK])   # todavía en la recuperación: antes se perdía
    assert not ctrl.weapon.busy
    for _ in range(round(Config.PARRY_RECOVERY_SUCCESS / DT) + 2):
        step(inp, entity, world)
    assert ctrl.weapon.busy and ctrl.weapon.current.name == Config.WEAPON_COMBO[0]


def test_attack_does_not_survive_a_failed_parry():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.PARRY])
    step(inp, entity, world, pressed=[Action.ATTACK])
    t = 0.0
    while ctrl.parry.busy and t < 2:
        step(inp, entity, world)
        t += DT
    assert t > Config.WEAPON_BUFFER                     # ventana + recuperación larga: el toque ya venció
    step(inp, entity, world)
    assert not ctrl.weapon.busy


def test_push_drops_pending_attack():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.ATTACK])
    step(inp, entity, world, pressed=[Action.ATTACK])   # recordado como el siguiente golpe
    assert ctrl.buffers.pending(Action.ATTACK)
    ctrl.push(body, Vector2(-300, 0), 0.2)
    assert not ctrl.buffers.pending(Action.ATTACK)
