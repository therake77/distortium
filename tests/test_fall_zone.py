'''El vacío de un nivel (``FallZone``): cruzar la línea derrota al jugador una sola vez, por el camino de siempre.'''
import pytest
from pygame import Vector2

from distortium.entities.health import Health, HealthEvent
from distortium.levels.level_events import LevelEvents, PlayerDied
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.fall_zone import FallZone
from distortium.world.ground.ground import Ground
from tests.test_boss_frog import DT, RecordingInput, _player, _steps

KILL_Y = 900.0


def _open_air(assets, y : float = 600.0):
    '''Un mundo sin suelo con el jugador en el aire, a la altura ``y``.'''
    world = World(Background([]), Ground([]), vfx=VfxLibrary(assets))
    player = _player(assets, RecordingInput(), 400.0, 0.0)
    player.position = Vector2(400.0, y)
    world.add(player)
    return world, player


def test_health_kill_ignores_invulnerability_and_announces_once():
    health = Health(5, invulnerability=1.0)
    seen = []
    health.subscribe(lambda event, amount: seen.append(event))
    health.shield_for(30.0)
    assert not health.damage(1)                     # el escudo frena el daño normal
    assert health.kill() and not health.alive
    assert not health.kill()
    assert seen == [HealthEvent.DIED]


def test_falling_below_the_line_kills_the_player_once_through_the_usual_path(assets):
    world, player = _open_air(assets)
    events = LevelEvents()
    died = []
    events.subscribe(died.append)
    events.watch_player(player)
    zone = FallZone(player, KILL_Y)
    world.add_system(zone)
    healths = []
    player.health.subscribe(lambda event, amount: healths.append(event))
    player.health.shield_for(60.0)                  # ni la invulnerabilidad salva del vacío

    _steps(world, 30)
    assert player.health.alive and not zone.triggered       # todavía cae sobre la línea
    _steps(world, int(2.0 / DT))
    assert zone.triggered and not player.health.alive and player.rect.top > KILL_Y
    assert healths.count(HealthEvent.DIED) == 1
    assert not player.controller.enabled and player.mist_yield.elapsed is not None
    _steps(world, int((player.mist_yield.DURATION + 0.5) / DT))
    assert len([event for event in died if isinstance(event, PlayerDied)]) == 1
    _steps(world, 120)
    assert len(died) == 1 and healths.count(HealthEvent.DIED) == 1


def test_fall_zone_ignores_the_dead_and_whoever_stays_above(assets):
    world, player = _open_air(assets, y=0.0)
    player.body.gravity_scale = 0.0                 # flota: nunca llega a la línea
    zone = FallZone(player, KILL_Y)
    world.add_system(zone)
    _steps(world, 120)
    assert player.health.alive and not zone.triggered

    dead_world, dead = _open_air(assets, y=KILL_Y + 100.0)
    dead.health.kill()
    dead_zone = FallZone(dead, KILL_Y)
    dead_world.add_system(dead_zone)
    _steps(dead_world, 3)
    assert not dead_zone.triggered


@pytest.mark.parametrize("line", [400.0, 2000.0])
def test_fall_zone_is_just_a_line(assets, line : float):
    world, player = _open_air(assets, y=1000.0)
    zone = FallZone(player, line)
    world.add_system(zone)
    _steps(world, 3)
    assert zone.triggered == (line < 1000.0)
