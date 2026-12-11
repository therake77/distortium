'''El parry con peso: sonido, retroceso alejándose del golpe, contragolpe a tiempo y la ventana sin cambios.'''
from pygame import Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.movement_state import MovementState
from distortium.input.action import Action
from distortium.levels.professor_clips import ProfessorClips
from distortium.shared.config import Config
from tests.support import FakeWorld, make_player, step


def parry_hit(player, origin):
    return player.receive_hit(Attack(origin=Vector2(origin), damage=1, knockback=Vector2(400, 300)))


def test_parry_sounds_once_and_recoils_away(assets, sounds):
    inp, player = make_player(assets, sounds)
    world = FakeWorld()
    step(inp, player, world, pressed=[Action.PARRY])
    step(inp, player, world)
    x0 = player.position.x
    assert parry_hit(player, player.center + Vector2(150, 0)) == HitResult.PARRIED
    assert sounds.played.count(SoundCue.PARRY) == 1
    assert player.health.current == Config.PLAYER_MAX_HEALTH
    states = set()
    for _ in range(40):
        step(inp, player, world)
        states.add(player.state)
    assert -35 <= player.position.x - x0 <= -20
    assert MovementState.HURT not in states and MovementState.RUN not in states
    assert MovementState.PARRY_RIPOSTE in states
    assert player.facing == 1


def test_recoil_from_the_left(assets, sounds):
    inp, player = make_player(assets, sounds, facing=-1)
    world = FakeWorld()
    step(inp, player, world, pressed=[Action.PARRY])
    x0 = player.position.x
    parry_hit(player, player.center + Vector2(-150, 0))
    for _ in range(40):
        step(inp, player, world)
    assert 20 <= player.position.x - x0 <= 35


def test_riposte_comes_out_right_after_the_recovery(assets, sounds):
    inp, player = make_player(assets, sounds)
    world = FakeWorld()
    step(inp, player, world, pressed=[Action.PARRY])
    parry_hit(player, player.center + Vector2(150, 0))
    while player.controller.parry.busy:
        step(inp, player, world)
    recoil_left = player.controller.recoil_timer.remaining
    step(inp, player, world, pressed=[Action.ATTACK])
    assert player.controller.weapon.busy
    assert recoil_left > 0                          # el retroceso no bloquea el contragolpe
    assert player.controller.parry_bonus.amount == Config.PARRY_BONUS_DAMAGE


def test_push_and_dash_cut_the_recoil(assets, sounds):
    inp, player = make_player(assets, sounds)
    world = FakeWorld()
    step(inp, player, world, pressed=[Action.PARRY])
    parry_hit(player, player.center + Vector2(150, 0))
    player.knock_back(Vector2(-300, 0), 0.1)
    assert not player.controller.recoil_timer.active
    inp, player = make_player(assets, sounds)
    step(inp, player, world, pressed=[Action.PARRY])
    parry_hit(player, player.center + Vector2(150, 0))
    for _ in range(12):
        step(inp, player, world)                    # termina la recuperación del parry (0,08 s)
    step(inp, player, world, pressed=[Action.DASH])
    assert player.controller.dash.active and not player.controller.recoil_timer.active


def test_no_parry_no_sound_no_recoil(assets, sounds):
    inp, player = make_player(assets, sounds)
    parry_hit(player, player.center + Vector2(150, 0))
    assert SoundCue.PARRY not in sounds.played
    assert not player.controller.recoil_timer.active


def test_window_and_clip_unchanged():
    clips = ProfessorClips.all()
    assert abs(clips["parry"].duration - Config.PARRY_WINDOW) < 1e-9
    assert ProfessorClips.PARRY_HIT < Config.PARRY_WINDOW
    assert (Config.PARRY_WINDOW, Config.PARRY_RECOVERY_SUCCESS, Config.PARRY_RECOVERY_FAIL) == (0.34, 0.08, 0.28)
    assert Config.PARRY_BONUS_DAMAGE == 2
