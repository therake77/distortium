from __future__ import annotations

import random

from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.bosses.tiger.pillar import Pillar, PillarSprite
from distortium.bosses.tiger.tiger import Tiger
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_fight import TigerFight, VictoryPhase
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_states import Swipe
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.bosses.tiger.whisperer import Whisperer
from distortium.bosses.tiger.whisperer_rig import WhispererRig
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.levels.tiger_arena_builder import TigerArenaBuilder
from distortium.shared.config import Config
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from tests.support import FakeWorld, make_player

DT = Config.FIXED_DT


def _build_fight(assets):
    ts, cols = 32, 50
    grid = ["." * cols if row < 21 else "#" * cols for row in range(24)]
    vfx = VfxLibrary(assets)
    world = World(Background([]), Ground([TileLayer(grid, {"#": Material.invisible(solid=True)}, ts)]), vfx=vfx)
    arena = ArenaBounds(ts, (cols - 1) * ts, 21 * ts)
    _, player = make_player(assets)
    player.position = Vector2(300, arena.floor_y - player.rect.height)
    player.health.locked = True
    world.add(player)
    sprite = PillarSprite(assets, TigerArenaBuilder.PILLAR_HEIGHT)
    pillars = [Pillar(sprite, x, arena.floor_y, TigerArenaBuilder.PILLAR_TINT) for x in TigerArenaBuilder.PILLAR_XS]
    marks = [FloorMark(vfx, x, arena.floor_y) for x in TigerArenaBuilder.PILLAR_XS]
    for entity in (*pillars, *marks):
        world.add(entity)
    fight = TigerFight(
        world,
        player,
        arena,
        TigerArenaBuilder.TIGER_SPAWN_X,
        Skeleton.load(TigerRig.spec(), assets, T.HEIGHT),
        Skeleton.load(WhispererRig.spec(), assets, T.FIGURE_REST_HEIGHT),
        pillars,
        marks,
        random.Random(3),
    )
    world.add_system(fight)
    return world, player, fight


def test_swipe_parry_window_and_health_tuning(assets):
    assert T.MAX_HEALTH == 33
    assert T.SWIPE_WINDUP >= 0.56
    assert T.GLINT_LEAD >= 0.48
    assert T.PARRY_STUN >= 2.0

    world = FakeWorld()
    _, player = make_player(assets)
    arena = ArenaBounds(0.0, 1600.0, 700.0)
    skeleton = Skeleton.load(TigerRig.spec(), assets, T.HEIGHT)
    tiger = Tiger(Vector2(600, 700 - T.BODY_SIZE[1]), skeleton, player, arena, random.Random(1))
    tiger.world = world
    events: list[TigerEvent] = []
    tiger.subscribe(events.append)

    tiger.machine.change(Swipe())
    assert tiger.strike.build_attack().parryable is True

    warn_time = None
    hit_time = None
    elapsed = 0.0
    for _ in range(round((T.SWIPE_WINDUP + T.SWIPE_ACTIVE) / DT) + 5):
        tiger.machine.update(DT)
        elapsed += DT
        if warn_time is None and TigerEvent.WARNED_PARRY in events:
            warn_time = elapsed
        if hit_time is None and TigerEvent.SWIPED in events:
            hit_time = elapsed
            break

    assert warn_time is not None and hit_time is not None
    assert hit_time - warn_time >= 0.48 - DT


def test_whisperer_dies_in_one_melee_hit(assets):
    assert T.FIGURE_HEALTH == 1
    sprite = PillarSprite(assets, TigerArenaBuilder.PILLAR_HEIGHT)
    pillar = Pillar(sprite, 400.0, 672.0, TigerArenaBuilder.PILLAR_TINT)
    pillar.progress = 1.0
    pillar.direction = 0
    _, player = make_player(assets)
    whisperer = Whisperer(
        Skeleton.load(WhispererRig.spec(), assets, T.FIGURE_REST_HEIGHT),
        pillar,
        player,
        facing=-1,
        first_wave_delay=T.WAVE_FIRST_DELAY,
    )

    result = whisperer.receive_hit(Attack(origin=Vector2(350.0, pillar.top_y), damage=1, ranged=False))
    assert result == HitResult.KILLED
    assert whisperer.dying is True
    assert whisperer.voice is False


def test_pillar_height_reachable_in_at_most_three_jumps(assets):
    assert TigerArenaBuilder.PILLAR_HEIGHT == 340
    single_jump_height = Config.PLAYER_JUMP_SPEED ** 2 / (2 * Config.GRAVITY)
    assert TigerArenaBuilder.PILLAR_HEIGHT / 3 < single_jump_height

    vfx = VfxLibrary(assets)
    arena = TigerArenaBuilder(assets, vfx).at(0, 672).with_height(720).build()
    assert len(arena.pillars) == 3
    for pillar in arena.pillars:
        assert pillar.sprite.size.y == 340


def test_tiger_fight_ends_after_max_whisper_cycles_even_with_survivors(assets):
    assert T.MAX_WHISPER_CYCLES == 1
    world, player, fight = _build_fight(assets)

    fight.tiger.health.damage(fight.tiger.health.maximum * 0.6)
    for _ in range(round(10.0 / DT)):
        world.update(DT)
        if fight.phase == "susurros":
            break
    assert fight.phase == "susurros"
    assert len(fight.figures) == 3

    for _ in range(round((T.WHISPER_TIME + 0.5) / DT)):
        world.update(DT)
        if fight.phase == "regeneracion":
            break
    assert fight.phase == "regeneracion"
    assert fight.whisper_cycles == 1
    assert fight.final is True

    for _ in range(round(5.0 / DT)):
        world.update(DT)
        if fight.phase == "tigre":
            break
    assert fight.phase == "tigre"

    fight.tiger.health.invulnerability.stop()
    fight.tiger.health.locked = False
    fight.tiger.health.damage(fight.tiger.health.current)
    world.update(DT)
    world.update(DT)

    assert fight.machine.is_in(VictoryPhase)
    assert fight.finished is True
