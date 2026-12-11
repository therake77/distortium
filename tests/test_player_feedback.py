'''El feedback de visuales y cámara al recibir daño y al morir: sale de observers, con el mundo en el update.'''
from pygame import Vector2

from distortium.entities.attack import Attack
from distortium.vfx.impact_tuning import ImpactTuning
from tests.support import DT, FakeWorld, make_player


def test_hurt_asks_for_its_preset_on_the_side_the_blow_came_from(assets, sounds):
    _inp, player = make_player(assets, sounds)
    world = FakeWorld()
    player.health.invulnerability.stop()
    player.receive_hit(Attack(origin=Vector2(player.center.x + 80, player.center.y), damage=1))
    assert world.impacts == []
    player.hurt_feedback.update(DT, world)
    assert [impact[0] for impact in world.impacts] == [ImpactTuning.PLAYER_HURT]
    point = world.impacts[0][1]
    assert player.center.x < point.x < player.center.x + 80
    assert point.y == player.center.y
    player.hurt_feedback.update(DT, world)
    assert len(world.impacts) == 1


def test_hurt_without_an_origin_lands_on_the_player(assets, sounds):
    _inp, player = make_player(assets, sounds)
    world = FakeWorld()
    player.health.invulnerability.stop()
    player.receive_hit(Attack(damage=1))
    player.hurt_feedback.update(DT, world)
    assert world.impacts[0][1] == Vector2(player.center)


def test_a_parried_blow_asks_for_no_hurt_preset(assets, sounds):
    _inp, player = make_player(assets, sounds)
    world = FakeWorld()
    player.health.invulnerability.stop()
    player.receive_hit(Attack(origin=Vector2(player.center.x + 80, player.center.y), damage=0))
    player.hurt_feedback.update(DT, world)
    assert world.impacts == []


def test_death_asks_for_its_preset_once(assets, sounds):
    _inp, player = make_player(assets, sounds)
    world = FakeWorld()
    mist = player.mist_yield
    mist.start()
    mist.update(DT, player, world)
    mist.update(DT, player, world)
    assert [impact[0] for impact in world.impacts] == [ImpactTuning.PLAYER_DEATH]
    assert world.impacts[0][1] == Vector2(player.center)
    mist.reset()
    mist.start()
    mist.update(DT, player, world)
    assert len(world.impacts) == 2

