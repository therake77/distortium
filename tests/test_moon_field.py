'''La luna rota del jefe 3: los pedazos (agrietar, caer, plataforma), el campo (qué agrietar), el vacío que
derrota al jugador, los ataques de la rana adaptados a las plataformas y la arena armada en los dos niveles.'''
import random

import pytest
from pygame import Vector2

from distortium.bosses.frog.frog_clips import FrogClips
from distortium.bosses.frog.frog_states import CoverSky, Croak, IdleWait, SlamJump
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.moon_layout import MoonLayout, MoonReach
from distortium.bosses.frog.moon_shard import ShardEvent, ShardState
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.entities.base import Entity
from distortium.entities.player import Player
from distortium.input.action import Action
from distortium.levels.boss_three_arena import BossThreeArenaLevel
from distortium.levels.floor_three import FloorThreeLevel
from distortium.levels.frog_arena_builder import FrogArena, FrogArenaBuilder
from distortium.levels.level_events import ArenaLocked, PlayerDied
from distortium.physics.body import Body
from distortium.shared.config import Config
from distortium.world.fall_zone import FallZone
from tests.test_boss_frog import DT, RecordingInput, RecordingRenderer, _frog, _player, _steps, moon_world


def _on(shard, entity) -> None:
    '''Pone a ``entity`` de pie sobre ``shard``, en su centro.'''
    assert entity.body is not None
    entity.position = Vector2(shard.center_x - entity.body.size.x / 2, shard.surface_y - entity.body.size.y)
    entity.body.velocity = Vector2(0, 0)


def _scene(assets):
    '''Mundo con la luna, el jugador sobre la entrada y la rana sobre el trono.'''
    world, field, arena = moon_world(assets)
    player = _player(assets, RecordingInput(), 0.0, 0.0)
    _on(field.entry, player)
    world.add(player)
    frog = _frog(assets, world, arena, player, 0.0)
    frog.field = field
    frog.machine.change(IdleWait(999.0))                            # quieta: cada prueba le ordena lo suyo
    _on(field.throne, frog)
    field.guard(frog)
    _steps(world, 5)
    return world, field, player, frog


# ---------------------------------------------------------------------- el plano

def test_layout_is_reachable_and_every_piece_has_a_neighbour(assets):
    field = MoonField.build(assets, MoonLayout.standard(), 0.0, 640.0, 980.0)
    assert len(field.shards) >= 6
    assert field.entry.surface_y == 640.0                           # la entrada, al nivel del agua
    assert field.entry.covers(Player.BODY_WIDTH / 2 + 220.0)        # el checkpoint (x = 220) cae sobre ella
    ledges = [shard.ledge for shard in field]
    for shard in field:
        assert shard.rect.left >= 0 and shard.rect.right <= FrogArenaBuilder.width()
        assert any(MoonReach.linked(shard.ledge, other) for other in ledges if other is not shard.ledge)
    assert MoonReach.connected(field.throne.ledge, [shard.ledge for shard in field if not shard.is_throne])
    # lo que dice el alcance sale de la configuración del jugador (salto ~115 px, un dash de ~100 px)
    assert 100.0 < MoonReach.max_rise() < Config.PLAYER_JUMP_SPEED ** 2 / (2 * Config.GRAVITY)
    assert MoonReach.max_gap(0.0) > MoonReach.DASH_DISTANCE


def _hop(assets, start : int, goal : int, straight : bool, dash : bool = False) -> bool:
    '''Con el controlador real: salta de la pieza ``start`` a la ``goal`` (corriendo hacia ella o recto hacia arriba).'''
    world, field, arena = moon_world(assets)
    origin, goal_shard = field.shards[start], field.shards[goal]
    inp = RecordingInput()
    player = _player(assets, inp, 0.0, 0.0)
    player.health.locked = True
    world.add(player)
    side = 1 if goal_shard.center_x > origin.center_x else -1
    left = goal_shard.center_x - 12.0 if straight else (origin.right - 26.0 if side > 0 else origin.left + 2.0)
    player.position = Vector2(left, origin.surface_y - Player.BODY_HEIGHT)
    _steps(world, 30)
    for step in range(int(2.0 / DT)):
        inp.clear_frame()
        if step == 0:
            inp.tap(Action.JUMP)
        if step < 60:
            inp.held_actions.add(Action.JUMP)
        if not straight:
            inp.held_actions.add(Action.RIGHT if side > 0 else Action.LEFT)
        if dash and step == 20:
            inp.tap(Action.DASH)
        world.update(DT)
        if step > 10 and player.body.contacts.down and field.shard_under(player) is goal_shard:
            return abs(player.rect.bottom - goal_shard.surface_y) < 2.0
    return False


def test_the_hardest_hops_are_reachable_with_the_real_controller(assets):
    assert _hop(assets, 0, 2, straight=False)                   # entrada -> trono (el hueco más ancho)
    assert _hop(assets, 0, 1, straight=False)                   # entrada -> pieza alta de la izquierda
    assert _hop(assets, 2, 3, straight=True)                    # trono -> pieza alta sobre el trono
    assert _hop(assets, 4, 3, straight=False)                   # derecha -> pieza alta sobre el trono
    assert _hop(assets, 5, 0, straight=False)                   # la baja -> la entrada
    assert _hop(assets, 2, 4, straight=False, dash=True)        # trono -> derecha (con un dash)


def test_reach_rules():
    from distortium.bosses.frog.moon_layout import Ledge
    base = Ledge(0.0, 100.0, 0.0)
    assert MoonReach.linked(base, Ledge(160.0, 260.0, -40.0))
    assert not MoonReach.linked(base, Ledge(160.0, 260.0, -180.0))      # más alto que un salto
    assert not MoonReach.linked(base, Ledge(900.0, 1000.0, 0.0))        # demasiado lejos
    assert MoonReach.can_cross(Ledge(900.0, 1000.0, -100.0), Ledge(780.0, 880.0, 0.0))     # bajar es más fácil que subir
    assert not MoonReach.connected(base, [Ledge(160.0, 260.0, 0.0), Ledge(900.0, 1000.0, 0.0)])


# ---------------------------------------------------------------------- un pedazo

def test_shard_cracks_falls_and_removes_its_platform(assets):
    world, field, arena = moon_world(assets)
    shard = field.shards[1]
    seen = []
    field.subscribe(lambda event, piece: seen.append((event, piece)))
    assert shard.platform_layer in world.ground.layers and shard.state is ShardState.FIRM

    assert shard.crack() and shard.state is ShardState.CRACKED
    assert not shard.crack()                                        # ya está agrietado
    assert seen == [(ShardEvent.CRACKED, shard)]
    _steps(world, int(T.MOON_CRACK_WARNING / DT) - 5)
    assert shard.state is ShardState.CRACKED and shard.platform_layer in world.ground.layers   # todavía sostiene
    assert shard.standable
    _steps(world, 10)
    assert shard.state is ShardState.FALLING and not shard.standable
    assert shard.platform_layer not in world.ground.layers and not shard.platform_layer.collidable
    assert seen[-1] == (ShardEvent.FELL, shard)

    top = shard.rect.y
    _steps(world, 30)
    assert shard.rect.y > top
    fast = shard.rect.y - top
    _steps(world, 30)
    assert shard.rect.y - top > 2 * fast                            # acelera
    _steps(world, int(2.0 / DT))
    assert shard.state is ShardState.GONE and shard not in world.entities
    assert shard not in field.alive and len(field.alive) == len(field.shards) - 1
    assert [event for event, _ in seen] == [ShardEvent.CRACKED, ShardEvent.FELL]


def test_player_stands_on_a_shard_until_it_falls(assets):
    world, field, arena = moon_world(assets)
    shard = field.shards[4]
    player = _player(assets, RecordingInput(), 0.0, 0.0)
    _on(shard, player)
    player.position.y -= 40.0
    world.add(player)
    _steps(world, 60)
    assert player.body.contacts.down and player.rect.bottom == pytest.approx(shard.surface_y, abs=1.0)
    player.health.locked = True                                     # solo mira la plataforma, no la derrota
    shard.crack()
    _steps(world, int(T.MOON_CRACK_WARNING / DT) + 5)
    assert shard.state is ShardState.FALLING
    _steps(world, 40)
    assert not player.body.contacts.down and player.rect.bottom > shard.surface_y + 20.0


def test_cracked_shard_draws_a_glow_with_the_same_image(assets):
    world, field, arena = moon_world(assets)
    shard = field.shards[1]
    renderer = RecordingRenderer()
    shard.draw(renderer, Vector2(0, 0))
    assert [entry[0] for entry in renderer.images] == [shard.sprite]            # entero: una sola imagen
    shard.crack()
    _steps(world, 60)
    renderer = RecordingRenderer()
    shard.draw(renderer, Vector2(0, 0))
    assert len(renderer.images) == 2 and all(entry[0] is shard.sprite for entry in renderer.images)
    assert renderer.images[1][2]["blend"].name == "ADD" and not renderer.rects


def test_shard_waits_while_a_guarded_entity_stands_on_it(assets):
    world, field, player, frog = _scene(assets)
    shard = field.shards[4]
    _on(shard, frog)
    _steps(world, 10)
    assert field.shard_under(frog) is shard
    shard.crack()
    _steps(world, int(T.MOON_CRACK_WARNING / DT) + 60)
    assert shard.state is ShardState.CRACKED and shard.platform_layer in world.ground.layers   # espera a que se baje
    _on(field.throne, frog)
    _steps(world, 5)
    assert shard.state is ShardState.FALLING


# ---------------------------------------------------------------------- el campo

def test_field_queries(assets):
    world, field, player, frog = _scene(assets)
    throne = field.throne
    assert throne.is_throne and field.entry is field.shards[0]
    assert field.floor_at(throne.center_x) == throne.surface_y
    assert field.floor_at(field.entry.right + 20.0) is None or field.floor_at(field.entry.right + 20.0) != field.entry.surface_y
    assert field.floor_at(5000.0) is None
    assert field.shard_under(player) is field.entry and field.shard_under(frog) is throne
    player.position.y -= 80.0                                       # en el aire sobre la entrada
    assert field.shard_under(player) is field.entry
    player.position.x = 1520.0 - 12.0                               # más allá de todo
    assert field.shard_under(player) is None
    assert field.nearest(1520.0) is field.shards[4]
    assert field.room_ahead(frog, 1) > 0
    # la superficie de arriba gana donde se superponen dos piezas
    high = field.shards[3]
    assert field.floor_at(high.center_x) == high.surface_y < throne.surface_y


def test_crack_next_never_picks_the_throne_or_an_occupied_piece_and_stops_at_the_minimum(assets):
    world, field, player, frog = _scene(assets)
    _on(field.shards[4], frog)
    _steps(world, 5)
    rng = random.Random(11)
    busy = {field.shard_under(player), field.shard_under(frog)}
    assert len(busy) == 2 and field.throne not in busy
    picked = []
    while True:
        shard = field.crack_next(rng, frog, player)
        if shard is None:
            break
        picked.append(shard)
        assert shard.state is ShardState.CRACKED
        rest = [piece.ledge for piece in field.firm if not piece.is_throne]
        assert MoonReach.connected(field.throne.ledge, rest)        # lo que queda siempre se alcanza
    assert picked and field.throne not in picked
    assert not busy & set(picked)
    firm_outer = [piece for piece in field.firm if not piece.is_throne]
    assert len(firm_outer) >= T.MOON_MIN_OUTER and field.throne.state is ShardState.FIRM
    assert field.crack_next(rng, frog, player) is None              # ya no agrieta más


def test_crack_next_leaves_exactly_the_minimum_when_nobody_blocks(assets):
    world, field, arena = moon_world(assets)
    nobody = Entity(Vector2(5000.0, 0.0), body=Body(size=Vector2(10, 10)))
    rng = random.Random(3)
    cracked = [field.crack_next(rng, nobody, nobody) for _ in range(len(field.shards))]
    assert len([shard for shard in cracked if shard is not None]) == len(field.shards) - 1 - T.MOON_MIN_OUTER
    assert len([piece for piece in field.firm if not piece.is_throne]) == T.MOON_MIN_OUTER


def test_crack_next_does_not_isolate_a_piece():
    from distortium.bosses.frog.moon_layout import Ledge
    throne = Ledge(400.0, 1200.0, 0.0)
    bridge = Ledge(1300.0, 1400.0, 0.0)             # único puente
    beyond = Ledge(1500.0, 1600.0, 0.0)             # solo se llega por el puente
    assert MoonReach.connected(throne, [bridge, beyond])
    assert not MoonReach.connected(throne, [beyond])


# ---------------------------------------------------------------------- ataques de la rana

def test_slam_lands_on_the_piece_under_the_player(assets):
    for index in (0, 4):                            # la de la entrada (baja) y la de la derecha (alta)
        world, field, player, frog = _scene(assets)
        shard = field.shards[index]
        _on(shard, player)
        _steps(world, 5)
        assert field.shard_under(player) is shard
        frog.machine.change(SlamJump(player.center.x))
        world.update(DT)
        marks = [entity for entity in world.entities if isinstance(entity, FloorMark)]
        assert len(marks) == 1 and marks[0].floor_y == shard.surface_y
        assert shard.left <= marks[0].position.x <= shard.right
        landed = False
        for _ in range(int(4.0 / DT)):
            world.update(DT)
            if not frog.machine.is_in(SlamJump):
                landed = True
                break
        assert landed
        assert frog.rect.bottom == pytest.approx(shard.surface_y, abs=1.5)
        assert shard.covers(frog.center.x) and frog.rect.top < field.void_y
        assert not any(isinstance(entity, FloorMark) and entity.alive for entity in world.entities)


def test_slam_aims_at_the_nearest_piece_when_the_player_is_over_the_void(assets):
    world, field, player, frog = _scene(assets)
    player.position = Vector2(field.entry.right + 25.0, field.entry.surface_y - 200.0)
    x, y = frog.slam_landing(player.center.x)
    shard = field.shard_under(player) or field.nearest(player.center.x)
    assert y == shard.surface_y and shard.left <= x <= shard.right


def test_croak_pulls_toward_the_frog_and_never_off_the_piece(assets):
    for index in (0, 4):                            # a la izquierda y a la derecha de la rana
        world, field, player, frog = _scene(assets)
        shard = field.shards[index]
        _on(shard, player)
        _steps(world, 5)
        start = player.center.x
        side = 1 if frog.center.x > start else -1
        frog.machine.change(Croak())
        for _ in range(int(2.4 / DT)):
            world.update(DT)
            assert player.rect.bottom <= shard.surface_y + 1.0      # nunca cae
        assert (player.center.x - start) * side > 20.0              # se acercó a la rana
        assert field.shard_under(player) is shard and player.health.alive


def test_croak_stops_next_to_the_frog(assets):
    world, field, player, frog = _scene(assets)
    player.position.x = frog.center.x - 120.0
    player.position.y = field.throne.surface_y - 54.0
    _steps(world, 5)
    frog.machine.change(Croak())
    _steps(world, int(2.4 / DT))
    assert abs(frog.center.x - player.center.x) >= frog.body_half_width + T.CROAK_FROG_GAP - 40.0


def test_tadpoles_spawn_on_pieces(assets):
    world, field, player, frog = _scene(assets)
    spawned = frog.spawn_tadpoles(world)
    assert len(spawned) == T.TADPOLE_GROUP_SIZE
    for tadpole in spawned:
        box = tadpole.rect
        shard = field.shard_under(tadpole)
        assert shard is not None and box.bottom == pytest.approx(shard.surface_y, abs=1.0)
        assert shard.left <= box.centerx <= shard.right
    _steps(world, 20)
    assert all(tadpole.alive and field.shard_under(tadpole) is not None for tadpole in spawned)
    # desde una pieza chica no nacen en el aire
    _on(field.shards[4], frog)
    _steps(world, 5)
    for tadpole in frog.spawn_tadpoles(world):
        assert field.shard_under(tadpole) is not None


def test_cover_sky_hovers_above_the_throne(assets):
    world, field, player, frog = _scene(assets)
    _on(field.shards[4], frog)                      # sale de una pieza de la derecha
    _steps(world, 5)
    frog.health.damage(T.MAX_HEALTH * 0.55)
    frog.machine.change(CoverSky())
    highest = frog.rect.bottom
    for _ in range(int(6.0 / DT)):
        world.update(DT)
        highest = min(highest, frog.rect.bottom)
        if not frog.machine.is_in(CoverSky):
            break
    assert highest < field.throne.surface_y - 200.0           # subió bien arriba del trono
    assert not frog.machine.is_in(CoverSky)
    assert field.shard_under(frog) is field.throne and frog.rect.bottom == pytest.approx(field.throne.surface_y, abs=1.5)
    assert frog.state != FrogClips.ON_BACK


# ---------------------------------------------------------------------- la arena en los dos niveles

def _check_arena(level, arena : FrogArena) -> None:
    layers = level.world.ground.layers
    assert arena.reflection in layers and arena.reflection.collidable        # antes: el reflejo, que se pisa
    assert not any(shard in level.world.entities for shard in arena.field)
    assert arena.rect.bottom == arena.bounds.floor_y + T.VOID_CAMERA_DEPTH   # la cámara ve el vacío
    level.world.update(DT)                                                   # (el jugador ya está dentro o lo está pronto)


def test_arena_builds_in_the_challenge_level_and_starts_with_the_shards(assets):
    level = BossThreeArenaLevel(assets, RecordingInput())
    arena = level.arena
    assert arena.reflection in level.world.ground.layers and arena.rect.bottom == 640 + T.VOID_CAMERA_DEPTH
    assert not any(row.strip(".") for row in FrogArenaBuilder.grid(5, 3))    # la arena no trae suelo
    events = []
    level.events.subscribe(events.append)
    level.world.update(DT)                                                   # el primer paso lo encierra
    fight = level.fight
    assert fight is not None and any(isinstance(event, ArenaLocked) for event in events)
    layers = level.world.ground.layers
    assert arena.reflection not in layers and not arena.reflection.collidable
    assert all(shard.platform_layer in layers and shard in level.world.entities for shard in arena.field)
    assert any(isinstance(system, FallZone) for system in level.world.systems)
    zone = next(system for system in level.world.systems if isinstance(system, FallZone))
    assert zone.kill_y == arena.field.void_y and zone.target is level.player
    assert fight.field is arena.field and arena.field.shard_under(level.player) is arena.field.entry
    _steps(level.world, 240)
    assert level.player.health.alive and level.player.body.contacts.down        # reaparece en una pieza válida
    assert level.player.rect.bottom == pytest.approx(arena.field.entry.surface_y, abs=1.5)
    assert fight.frog.rect.top < arena.field.void_y and fight.frog.alive      # sigue peleando sobre la luna


def test_challenge_fall_defeats_the_player(assets):
    level = BossThreeArenaLevel(assets, RecordingInput())
    died = []
    level.events.subscribe(died.append)
    level.world.update(DT)
    level.player.position = Vector2(level.player.position.x + 380.0, level.arena.field.void_y - 80.0)   # sobre el hueco
    _steps(level.world, int(4.0 / DT))
    assert not level.player.health.alive
    assert len([event for event in died if isinstance(event, PlayerDied)]) == 1


def test_floor_three_arena_is_a_water_floor_until_the_player_crosses(assets):
    level = FloorThreeLevel(assets, RecordingInput())
    arena = level.arena
    ts = level.TILE_SIZE
    entry = len(level.GRID[0]) * ts
    assert arena.reflection in level.world.ground.layers and level.encounter.fight is None
    assert arena.rect.left == entry and arena.bounds.floor_y == level._floor_row() * ts
    hall_floor = level.world.ground.layers[0]
    assert hall_floor.grid[level._floor_row()][entry // ts - 1] == "#"         # el pasillo conserva su suelo
    assert set(hall_floor.grid[level._floor_row()][entry // ts:]) == {"."}     # la arena no tiene el suyo
    level.player.position = Vector2(entry + 20.0, arena.bounds.floor_y - Player.BODY_HEIGHT)
    level.player.body.velocity = Vector2(0, 0)
    _steps(level.world, 120)
    assert level.player.body.contacts.down and level.encounter.fight is None   # camina sobre el reflejo
    assert level.player.rect.bottom == pytest.approx(arena.bounds.floor_y, abs=1.5)
    level.player.position.x = arena.entry_x + 20.0
    level.world.update(DT)
    level.world.update(DT)
    fight = level.encounter.fight
    assert fight is not None and arena.reflection not in level.world.ground.layers
    _steps(level.world, 240)
    assert level.player.health.alive and level.player.body.contacts.down        # los pedazos lo sostienen


def test_checkpoint_respawn_starts_in_a_valid_state(assets):
    from distortium.scenes.game_session import GameSession
    first = FloorThreeLevel(assets, RecordingInput())
    session = GameSession("piso3")
    session.reach_checkpoint(Vector2(first.encounter.checkpoint))
    level = FloorThreeLevel(assets, RecordingInput(), session)
    _steps(level.world, 300)
    fight = level.encounter.fight
    assert fight is not None and level.player.health.alive and level.player.body.contacts.down
    assert level.arena.field.shard_under(level.player) is level.arena.field.entry
    assert level.player.rect.bottom == pytest.approx(level.arena.field.entry.surface_y, abs=1.5)


def test_reflection_draws_one_image_and_shards_draw_images(assets):
    level = BossThreeArenaLevel(assets, RecordingInput())
    reflection = level.arena.reflection
    renderer = RecordingRenderer()
    reflection.draw(renderer, Vector2(0, 300))
    assert [entry[0] for entry in renderer.images] == [reflection.image] and not renderer.rects
    assert reflection.image.get_width() == FrogArenaBuilder.width()
    top = renderer.images[0][1].y + reflection.margin + 300
    assert top == 640
    level.world.update(DT)
    renderer = RecordingRenderer()
    for shard in level.arena.field:
        shard.draw(renderer, Vector2(0, 0))
    assert len(renderer.images) == len(level.arena.field.shards)
