'''Jefe 3, la rana en el pozo (井底之蛙): rig del pack, ataques, pelea, piso 3 y la arena del desafío (la luna rota
está en ``test_moon_field``).'''
import inspect
import random
from pathlib import Path

import pytest
from pygame import Rect, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.frog.frog import Frog
from distortium.bosses.frog.frog_audio import FrogAudio
from distortium.bosses.frog.frog_clips import FrogClips
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_states import CoverSky, SlamJump
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.moon_layout import MoonLayout
from distortium.bosses.frog.moon_shard import ShardState
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.animation.skeleton import Skeleton
from distortium.challenges.challenge import ChallengeCatalog
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.perfect_chord import PerfectChord
from distortium.entities.player import Player
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.levels.arena import ArenaBuilder
from distortium.levels.boss_three_arena import BossThreeArenaLevel
from distortium.levels.floor_three import FloorThreeLevel
from distortium.levels.frog_arena_builder import FrogArenaBuilder
from distortium.levels.level_events import ArenaLocked, BossDefeated, CheckpointReached, LevelCompleted, PlayerDied
from distortium.levels.level_registry import LevelRegistry
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.render.renderer_factory import RendererFactory
from distortium.scenes.game_session import GameSession
from distortium.shared.config import Config
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material

DT = Config.FIXED_DT
FROG_SOURCES = Path(inspect.getfile(Frog)).parent


class RecordingInput(InputState):
    '''Entrada manual: ``tap`` aprieta una acción este paso; ``clear_frame`` olvida lo apretado.'''

    def __init__(self) -> None:
        super().__init__(source=lambda: [False] * 512)
        self.held_actions : set[Action] = set()
        self.pressed_actions : set[Action] = set()

    def tap(self, action : Action) -> None:
        self.held_actions.add(action)
        self.pressed_actions.add(action)

    def clear_frame(self) -> None:
        self.pressed_actions.clear()
        self.held_actions.clear()

    def is_held(self, action : Action) -> bool:
        return action in self.held_actions

    def was_pressed(self, action : Action) -> bool:
        return action in self.pressed_actions

    def was_released(self, action : Action) -> bool:
        return False


class RecordingRenderer:
    '''Anota lo que se dibuja (imágenes y rectángulos).'''

    def __init__(self) -> None:
        self.size = Vector2(1280, 720)
        self.logical_size = self.size
        self.images = []
        self.rects = []

    def draw(self, image, position, **kwargs) -> None:
        self.images.append((image, Vector2(position), kwargs))

    def fill_rect(self, rect, color) -> None:
        self.rects.append((Rect(rect), color))

    def reset_view(self) -> None:
        pass


def moon_world(assets) -> tuple[World, MoonField, ArenaBounds]:
    '''La luna rota sin nivel: un mundo sin suelo con los pedazos puestos (origen 0, agua en y = 640).'''
    field = MoonField.build(assets, MoonLayout.standard(), 0.0, 640.0, 640.0 + T.VOID_KILL_DEPTH)
    world = World(Background([]), Ground([]), vfx=VfxLibrary(assets))
    field.attach(world)
    return world, field, ArenaBounds(0.0, 1536.0, 640.0)


def _world(assets, floor_y : int = 512, width : int = 1280) -> tuple[World, ArenaBounds]:
    ts = 32
    floor_row = floor_y // ts
    grid = ["." * (width // ts) if r < floor_row else "#" * (width // ts) for r in range(20)]
    world = World(Background([]), Ground([TileLayer(grid, {"#": Material.invisible(solid=True)}, ts)]), vfx=VfxLibrary(assets))
    return world, ArenaBounds(0.0, float(width), float(floor_row * ts))


def _player(assets, inp, x : float, floor_y : float) -> Player:
    return Player(Vector2(x, floor_y - Player.BODY_HEIGHT), ProfessorAppearance.load(assets), inp)


def _frog(assets, world, arena, player, x : float, seed : int = 1) -> Frog:
    skeleton = Skeleton.load(FrogRig.spec(), assets, T.HEIGHT)
    frog = Frog(Vector2(x, arena.floor_y - T.BODY_SIZE[1]), skeleton, player, arena, FrogSprites.load(assets), random.Random(seed))
    world.add(frog)
    return frog


def _steps(world, n : int) -> None:
    for _ in range(n):
        world.update(DT)


# ---------------------------------------------------------------------- rig, clips, imágenes

def test_rig_from_the_pack_with_foot_contacts(assets):
    rig = FrogRig.spec()
    bones = {bone.name: bone for bone in rig.bones}
    assert bones[FrogRig.FOOT_NEAR].contacts == FrogRig.FOOT_CONTACTS
    assert bones[FrogRig.FOOT_FAR].contacts == FrogRig.FOOT_CONTACTS
    assert bones[FrogRig.HEAD].image == "sprites/rana/partes/01_cabeza.png"
    skeleton = Skeleton.load(rig, assets, T.HEIGHT)
    assert skeleton.height == pytest.approx(T.HEIGHT, abs=4.0)


def test_clips_cover_every_state(assets):
    clips = FrogClips.all()
    expected = {FrogClips.IDLE, FrogClips.JUMP_LOAD, FrogClips.JUMP_AIR, FrogClips.TONGUE_WINDUP, FrogClips.TONGUE_STRIKE,
                FrogClips.CROAK, FrogClips.COVER_SKY, FrogClips.ON_BACK, FrogClips.DISSOLVE}
    assert expected <= set(clips)
    for name in expected:
        assert clips[name].sample(0.1).angles


def test_sprites_are_files_not_code(assets):
    sprites = FrogSprites.load(assets)
    assert sprites.tongue.get_size() == (T.TONGUE_SEGMENT, round(T.TONGUE_THICKNESS))
    assert len(sprites.tadpole) == 2 and sprites.tadpole[0].get_size() == FrogSprites.TADPOLE_CELL
    for source in FROG_SOURCES.glob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert "pygame.draw" not in text and "fill_rect" not in text, source.name


def test_mouth_is_in_front_of_the_head(assets):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 200.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, 700.0)
    _steps(world, 2)
    mouth = frog.mouth_world()
    assert mouth.y < frog.rect.bottom
    assert frog.rect.left - 60 < mouth.x < frog.rect.right + 60


# ---------------------------------------------------------------------- ataques

def test_parried_tongue_pins_as_a_platform(assets):
    world, arena = _world(assets)
    inp = RecordingInput()
    player = _player(assets, inp, 360.0, arena.floor_y)
    player.facing = 1
    world.add(player)
    tongue = FrogTongue(Vector2(560.0, arena.floor_y - 60.0), Vector2(-1.0, 0.0), FrogSprites.load(assets).tongue, windup=0.05)
    world.add(tongue)
    _steps(world, 5)
    inp.tap(Action.PARRY)
    world.update(DT)
    inp.clear_frame()
    for _ in range(30):
        world.update(DT)
        if tongue.pinned:
            break
    assert tongue.pinned
    assert tongue.platform_layer in world.ground.layers

    player.position = Vector2(tongue.origin.x - 120.0, tongue.origin.y - Player.BODY_HEIGHT - 28.0)
    player.body.velocity = Vector2(0.0, 120.0)
    landed = False
    for _ in range(45):
        world.update(DT)
        if player.body.contacts.down and player.rect.bottom <= tongue.origin.y + 12.0:
            landed = True
            break
    assert landed
    _steps(world, int(T.TONGUE_PIN_TIME / DT) + 10)
    assert not tongue.alive and tongue.platform_layer not in world.ground.layers


def test_slam_marks_the_landing_and_clears_the_shadow(assets):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 300.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, 800.0)
    frog.machine.change(SlamJump(300.0))
    world.update(DT)
    marks = [entity for entity in world.entities if isinstance(entity, FloorMark)]
    assert len(marks) == 1 and abs(marks[0].position.x - 300.0) < 24.0
    for _ in range(180):
        world.update(DT)
        if not frog.machine.is_in(SlamJump):
            break
    assert not frog.machine.is_in(SlamJump)
    assert not any(isinstance(entity, FloorMark) and entity.alive for entity in world.entities)


def test_croak_pulls_the_player_toward_the_frog(assets):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 200.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, arena.center_x - T.BODY_SIZE[0] / 2, seed=2)
    start = player.center.x
    frog.trigger_croak()
    _steps(world, 90)
    assert player.center.x > start


def test_tadpoles_come_in_threes_and_die_to_any_hit(assets):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 200.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, 700.0, seed=3)
    frog.spawn_tadpoles(world)
    tadpoles = [entity for entity in world.entities if isinstance(entity, Tadpole)]
    assert len(tadpoles) == T.TADPOLE_GROUP_SIZE
    assert all(tadpole.frames is frog.sprites.tadpole for tadpole in tadpoles)
    renderer = RecordingRenderer()
    tadpoles[0].draw(renderer, Vector2(0, 0))
    assert renderer.images[0][0] in frog.sprites.tadpole
    assert tadpoles[0].receive_hit(Attack(origin=player.center, source=player, damage=1)) == HitResult.KILLED
    world.update(DT)
    assert not tadpoles[0].alive


def test_hit_while_covering_the_sky_crashes_on_its_back(assets):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 500.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, arena.center_x - T.BODY_SIZE[0] / 2, seed=4)
    events : list[FrogEvent] = []
    frog.subscribe(events.append)
    frog.health.damage(T.MAX_HEALTH * 0.55)
    assert frog.phase_two
    frog.machine.change(CoverSky())
    for _ in range(35):
        world.update(DT)
        if not frog.body.contacts.down:
            break
    assert frog.machine.is_in(CoverSky) and not frog.body.contacts.down
    frog.health.invulnerability.stop()
    assert frog.receive_hit(Attack(origin=player.center, source=player, damage=2)).landed
    assert frog.on_back and FrogEvent.CRASHED_ON_BACK in events
    assert frog.body.gravity_scale == 1.0           # al salir de tapar el cielo vuelve la gravedad normal


def test_perfect_chord_knocks_it_on_its_back(assets):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 600.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, 760.0)
    start = frog.health.current
    world.add(PerfectChord(Vector2(player.center), player))
    world.update(DT)
    assert frog.health.current == start - Config.CHORD_DAMAGE
    assert frog.on_back


def test_warnings_sound_through_frog_audio(assets, sounds):
    world, arena = _world(assets)
    player = _player(assets, RecordingInput(), 300.0, arena.floor_y)
    world.add(player)
    frog = _frog(assets, world, arena, player, 700.0)
    FrogAudio(sounds).bind(frog)
    frog.emit(FrogEvent.WARNED_PARRY)
    frog.emit(FrogEvent.WARNED_DANGER)
    frog.emit(FrogEvent.CROAKED)
    assert sounds.played == [SoundCue.GOLDEN_CHIME, SoundCue.RED_DISSONANCE, SoundCue.FROG_CROAK]


# ---------------------------------------------------------------------- la pelea

def _fight(assets, seed : int = 5):
    '''La pelea sobre la luna rota, sin nivel: mundo sin suelo, pedazos puestos y el jugador en la entrada.'''
    world, field, arena = moon_world(assets)
    player = _player(assets, RecordingInput(), field.entry.center_x - 12.0, field.entry.surface_y)
    world.add(player)
    fight = FrogFight(world, player, arena, field.throne.center_x + 120.0, Skeleton.load(FrogRig.spec(), assets, T.HEIGHT),
                      FrogSprites.load(assets), field, random.Random(seed))
    world.add_system(fight)
    return world, field, player, fight


def test_fight_info_and_readout(assets):
    assert isinstance(FrogFight.INFO, BossInfo)
    assert FrogFight.INFO.proverb == "井底之蛙"
    assert not inspect.isabstract(FrogFight)
    world, field, player, fight = _fight(assets)
    assert fight.info is FrogFight.INFO
    assert fight.boss_fraction == pytest.approx(1.0) and fight.phase == "pozo"
    assert fight.pending_fraction == 0.0 and fight.timer_fraction == 0.0
    fight.frog.health.damage(T.MAX_HEALTH * 0.6)
    assert fight.phase == "tapar_cielo"


def test_frog_sits_on_the_throne(assets):
    world, field, player, fight = _fight(assets)
    _steps(world, 30)
    throne = field.throne
    assert fight.frog.body.contacts.down
    assert fight.frog.rect.bottom == pytest.approx(throne.surface_y, abs=1.0)
    assert throne.covers(fight.frog.center.x)


def _hit(fight, player, damage : int) -> None:
    fight.frog.health.invulnerability.stop()
    fight.frog.receive_hit(Attack(origin=player.center, source=player, damage=damage))


def _cracked(field) -> list:
    return [shard for shard in field if shard.state is not ShardState.FIRM]


def test_death_clears_hazards_and_the_fight_ends_when_the_frog_is_gone(assets):
    world, field, player, fight = _fight(assets)
    _hit(fight, player, 2)
    world.update(DT)
    assert fight.hits == 1
    fight.frog.spawn_tadpoles(world)
    _hit(fight, player, T.MAX_HEALTH)
    assert fight.finished and not fight.cleared
    assert fight.boss_fraction == 0.0 and fight.phase == "victoria"
    world.update(DT)
    assert not any(isinstance(entity, Tadpole) and entity.alive for entity in world.entities)
    _steps(world, int(T.DISSOLVE_TIME / DT) + 30)
    assert fight.cleared and fight.clear_pause is None          # sin fondo de luna: la pausa de siempre


def test_cracks_follow_the_frogs_health_not_the_hits(assets):
    world, field, player, fight = _fight(assets)
    first, middle, last = fight.schedule
    assert (first, last) == (T.MOON_CRACK_FIRST, T.MOON_CRACK_LAST) and first > middle > last
    assert first - middle == pytest.approx(middle - last)               # parejas
    assert len(fight.schedule) == len(field.shards) - 1 - T.MOON_MIN_OUTER
    for _ in range(3):                                                  # golpes que no bajan de la primera marca
        _hit(fight, player, 1)
        _steps(world, 5)
    assert fight.frog.health.fraction > first and not _cracked(field)
    for threshold, expected in zip(fight.schedule, (1, 2, 3)):
        _hit(fight, player, 1)
        while fight.frog.health.fraction > threshold:
            _hit(fight, player, 1)
        _steps(world, 5)
        assert len(_cracked(field)) == expected                         # una pieza por cada marca cruzada
        assert fight.frog.health.fraction > 0.0
    assert sum(1 for shard in field if shard.state is ShardState.FIRM and not shard.is_throne) == T.MOON_MIN_OUTER
    assert field.throne.state is ShardState.FIRM
    _steps(world, 10)
    assert len(_cracked(field)) == 3                                    # sin marcas pendientes: no agrieta más


def test_cracks_are_spread_over_the_whole_fight(assets):
    world, field, player, fight = _fight(assets)
    marks = []
    while fight.frog.health.fraction > 0.1:
        _hit(fight, player, 1)
        before = len(_cracked(field))
        world.update(DT)
        if len(_cracked(field)) > before:
            marks.append(fight.hits)
    assert len(marks) == 3 and marks[0] > 4 and marks[-1] > T.MAX_HEALTH * 0.6      # no en los primeros golpes


def test_frog_balance_contract(assets):
    assert T.MOON_CRACK_WARNING >= 2.0
    assert T.TADPOLE_MAX_ALIVE <= 4
    assert T.MAX_HEALTH == 26
    world, field, player, fight = _fight(assets)
    marks = []
    while fight.frog.health.fraction > 0.1:
        _hit(fight, player, 1)
        before = len(_cracked(field))
        world.update(DT)
        if len(_cracked(field)) > before:
            marks.append(fight.hits)
    assert len(marks) == 3 and marks[0] > 4


def test_a_pending_crack_is_retried_until_a_piece_is_free(assets):
    world, field, player, fight = _fight(assets)
    calls = []
    real = field.crack_next

    def busy(rng, frog=None, who=None):
        calls.append(fight.elapsed)
        return None if len(calls) < 4 else real(rng, frog, who)

    field.crack_next = busy
    _hit(fight, player, 8)
    _steps(world, int(2.0 / DT))
    assert len(calls) >= 4 and len(_cracked(field)) == 1                # lo reintentó hasta lograrlo
    assert calls[1] - calls[0] == pytest.approx(T.MOON_CRACK_RETRY, abs=2 * DT)    # y con pausa entre intentos
    assert fight.cracks == 1


def test_frog_that_falls_into_the_void_goes_back_to_the_throne(assets):
    world, field, player, fight = _fight(assets)
    frog = fight.frog
    frog.position = Vector2(frog.position.x, field.void_y + 50.0)
    world.update(DT)
    assert frog.rect.bottom <= field.throne.surface_y + 1.0 and field.throne.covers(frog.center.x)
    lost = Tadpole(Vector2(700.0, field.void_y + 80.0), player, frog.sprites.tadpole)
    world.add(lost)
    world.update(DT)
    world.update(DT)
    assert not lost.alive


# ---------------------------------------------------------------------- arena, piso 3, registro

def test_arena_builder_base_is_shared():
    assert issubclass(FrogArenaBuilder, ArenaBuilder)
    assert FrogArenaBuilder.width() == FrogArenaBuilder.COLUMNS * FrogArenaBuilder.TILE_SIZE


def test_registered_as_third_floor_and_challenge():
    assert LevelRegistry.LEVELS["piso3"] is FloorThreeLevel
    assert LevelRegistry.LEVELS["jefe3"] is BossThreeArenaLevel
    assert Config.LEVEL_ORDER[-1] == "piso3"
    challenge = ChallengeCatalog.get("rana")
    assert challenge.level == "jefe3" and challenge.level in LevelRegistry.LEVELS
    assert challenge.title == FrogFight.INFO.proverb


def test_floor_three_runs_and_draws(display):
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "piso3")
    try:
        from distortium.shared.asset_manager import AssetManager
        assets = AssetManager(Config.ASSETS_DIR)
        level = FloorThreeLevel(assets, RecordingInput())
        _steps(level.world, 240)
        assert level.player.body.contacts.down     # bajó hasta el primer saliente
        assert level.encounter.fight is None        # todavía lejos de la arena
        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, Vector2(0, 100))
        renderer.end_frame()
        assert level.hud in level.world.hud.layers
        assert level.arena.reflection in level.world.ground.layers      # todavía el reflejo: la luna no se rompió
        assert not any(shard in level.world.entities for shard in level.arena.field)
    finally:
        renderer.close()


def test_floor_three_arena_win_and_death(assets):
    first = FloorThreeLevel(assets, RecordingInput())
    session = GameSession("piso3")
    session.reach_checkpoint(Vector2(first.encounter.checkpoint))

    level = FloorThreeLevel(assets, RecordingInput(), session)
    events = []
    level.events.subscribe(events.append)
    level.world.update(DT)
    assert any(isinstance(event, ArenaLocked) for event in events)
    assert any(isinstance(event, CheckpointReached) for event in events)
    fight = level.encounter.fight
    assert isinstance(fight, FrogFight) and level.arena.reflection not in level.world.ground.layers
    assert all(shard.platform_layer in level.world.ground.layers for shard in level.arena.field)
    assert level.hud.boss is fight
    fight.frog.health.invulnerability.stop()
    fight.frog.receive_hit(Attack(origin=level.player.center, source=level.player, damage=T.MAX_HEALTH))
    _steps(level.world, int((T.DISSOLVE_TIME + 2.0) / DT))
    defeated = [event for event in events if isinstance(event, BossDefeated)]
    assert defeated and defeated[0].info is FrogFight.INFO
    assert [type(event) for event in events if isinstance(event, LevelCompleted)] == [LevelCompleted]
    assert level.arena.backdrop.covered

    death = FloorThreeLevel(assets, RecordingInput(), session)
    died = []
    death.events.subscribe(died.append)
    death.player.health.damage(Config.PLAYER_MAX_HEALTH)
    _steps(death.world, 300)
    assert any(isinstance(event, PlayerDied) for event in died)


def test_challenge_arena_locks_at_once_and_draws(display):
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "jefe3")
    try:
        from distortium.shared.asset_manager import AssetManager
        level = LevelRegistry.create("jefe3", AssetManager(Config.ASSETS_DIR), RecordingInput())
        level.world.update(DT)
        assert isinstance(level.fight, FrogFight)
        for _ in range(4):
            _steps(level.world, 60)
            renderer.begin_frame((0, 0, 0))
            level.world.draw(renderer, Vector2(128, 16))
            renderer.end_frame()
        assert level.fight.frog.alive
    finally:
        renderer.close()
