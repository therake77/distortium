'''Las ráfagas de partículas del combate: salen de eventos, en el update siguiente, con el mundo.'''
from pygame import Vector2

from distortium.entities.combat import HitResult
from distortium.entities.movement_event import MovementEvent
from distortium.entities.parry import ParryEvent
from distortium.entities.sound_wave import WaveTier
from distortium.entities.thrown_fork import ThrownFork
from distortium.entities.wave_charge import WaveFired
from distortium.entities.weapon import WeaponHit
from distortium.vfx.impact_tuning import ImpactTuning
from distortium.vfx.particles.particle_tuning import ParticleTuning
from tests.conftest import RecordingSounds
from tests.support import FakeWorld, make_player


def test_bursts_on_hit_parry_and_tuned_wave(assets, sounds):
    inp, player = make_player(assets, sounds)
    world = FakeWorld()
    weapon = player.weapon
    for result in (HitResult.DAMAGED, HitResult.IGNORED):
        hit = WeaponHit(weapon.moves["sweep"], player, player, result, Vector2(40, 50), world)
        for listener in list(weapon.listeners):
            listener(hit)
    for listener in list(player.parry.listeners):
        listener(ParryEvent.SUCCEEDED)
    tiers = WaveTier.all()
    for tier, tuned in ((tiers[1], False), (tiers[2], True)):
        for listener in list(player.controller.charge.listeners):
            listener(WaveFired(tier, Vector2(70, 80), tuned))
    assert world.particles.bursts == []             # todavía no: salen con el mundo, en el update
    player.particles.update(world)
    specs = [burst[0] for burst in world.particles.bursts]
    assert specs == [ParticleTuning.HIT, ParticleTuning.PARRY, ParticleTuning.WAVE]
    assert world.particles.bursts[0][1] == Vector2(40, 50)
    assert world.particles.bursts[2][1] == Vector2(70, 80)
    player.particles.update(world)
    assert len(world.particles.bursts) == 3         # cada ráfaga sale una sola vez


def test_reset_drops_pending_bursts(assets, sounds):
    inp, player = make_player(assets, sounds)
    for listener in list(player.parry.listeners):
        listener(ParryEvent.SUCCEEDED)
    player.particles.reset()
    world = FakeWorld()
    player.particles.update(world)
    assert world.particles.bursts == []


def run_impacts(player) -> list:
    world = FakeWorld()
    player.particles.update(world)
    return world.impacts


def emit_move(player, event : MovementEvent) -> None:
    for listener in list(player.controller.listeners):
        listener(event)


def test_throw_and_catch_ask_for_their_presets_at_the_player(assets):
    _inp, player = make_player(assets, RecordingSounds())
    emit_move(player, MovementEvent.THROWN)
    emit_move(player, MovementEvent.CAUGHT)
    impacts = run_impacts(player)
    assert [impact[0] for impact in impacts] == [ImpactTuning.FORK_THROW, ImpactTuning.FORK_CATCH]
    assert all(impact[1] == Vector2(player.center) and impact[2] == player.facing for impact in impacts)


def test_fork_hit_uses_its_preset_instead_of_the_plain_burst(assets, sounds):
    _inp, player = make_player(assets, sounds)
    hit = WeaponHit(ThrownFork.MOVE, player, player, HitResult.DAMAGED, Vector2(120, 90), FakeWorld())
    for listener in list(player.weapon.listeners):
        listener(hit)
    world = FakeWorld()
    player.particles.update(world)
    assert [impact[0] for impact in world.impacts] == [ImpactTuning.FORK_HIT]
    assert world.impacts[0][1] == Vector2(120, 90)
    assert world.particles.bursts == []


def test_fork_hit_that_does_not_damage_asks_for_nothing(assets, sounds):
    _inp, player = make_player(assets, sounds)
    hit = WeaponHit(ThrownFork.MOVE, player, player, HitResult.IGNORED, Vector2(120, 90), FakeWorld())
    for listener in list(player.weapon.listeners):
        listener(hit)
    assert run_impacts(player) == []


def test_parry_adds_the_camera_punch_at_the_tines(assets, sounds):
    _inp, player = make_player(assets, sounds)
    for listener in list(player.parry.listeners):
        listener(ParryEvent.SUCCEEDED)
    world = FakeWorld()
    player.particles.update(world)
    assert [impact[0] for impact in world.impacts] == [ImpactTuning.PARRY_PUNCH]
    assert world.impacts[0][1] == player.fork_tip()
    assert [burst[0] for burst in world.particles.bursts] == [ParticleTuning.PARRY]


def test_landing_raises_dust_at_the_feet(assets, sounds):
    _inp, player = make_player(assets, sounds)
    emit_move(player, MovementEvent.LANDED)
    impacts = run_impacts(player)
    assert [impact[0] for impact in impacts] == [ImpactTuning.LANDING_DUST]
    assert impacts[0][1] == Vector2(player.rect.midbottom)


def test_reset_drops_pending_impacts(assets):
    _inp, player = make_player(assets, RecordingSounds())
    emit_move(player, MovementEvent.THROWN)
    player.particles.reset()
    assert run_impacts(player) == []
