'''Las ráfagas de partículas del combate: salen de eventos, en el update siguiente, con el mundo.'''
from pygame import Vector2

from distortium.entities.combat import HitResult
from distortium.entities.parry import ParryEvent
from distortium.entities.sound_wave import WaveTier
from distortium.entities.wave_charge import WaveFired
from distortium.entities.weapon import WeaponHit
from distortium.vfx.particles.particle_tuning import ParticleTuning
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
