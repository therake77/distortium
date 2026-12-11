'''Feedback de los jefes (F3): efectos de imagen, eventos de ataque, sonido, impacto y cobertura del mapa del plan.'''
from __future__ import annotations

import random
from dataclasses import dataclass

import pytest
from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.chest.chest_audio import ChestAudio
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_feedback import ChestFeedback
from distortium.bosses.chest.chest_states import ChestDissolve, PhaseTwoTransform
from distortium.bosses.chest.chest_tuning import ChestTuning as CT
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy
from distortium.bosses.frog.frog_audio import FrogAudio
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_feedback import FrogFeedback
from distortium.bosses.frog.frog_states import (
    Croak,
    SlamJump,
    SpawnTadpoles,
    TongueAttack,
)
from distortium.bosses.frog.frog_tuning import FrogTuning as FT
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.floor_mark import FloorMark
from distortium.bosses.tiger.pillar import Pillar, PillarSprite
from distortium.bosses.tiger.tiger import Tiger
from distortium.bosses.tiger.tiger_audio import TigerAudio
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_feedback import TigerFeedback
from distortium.bosses.tiger.tiger_fight import TigerFight
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_states import Charge, Leap, PounceWindup, Swipe
from distortium.bosses.tiger.tiger_tuning import TigerTuning as TT
from distortium.bosses.tiger.whisperer_rig import WhispererRig
from distortium.entities.effects import (
    ClawSlash,
    FrameEffect,
    GroundCrack,
    GroundWave,
    ImpactSpark,
    SpeedLines,
    Splash,
)
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.vfx.impact import ImpactPreset
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from tests.conftest import RecordingSounds
from tests.support import FakeWorld, make_player
from tests.test_boss_chest import Arena
from tests.test_boss_frog import RecordingInput, _frog, _player, _world

EFFECTS = (ClawSlash, ImpactSpark, GroundWave, GroundCrack, SpeedLines, Splash)


class RecordingRenderer:
    def __init__(self) -> None:
        self.size = Vector2(1280, 720)
        self.images = []

    def draw(self, image, position, **kwargs) -> None:
        self.images.append((image, Vector2(position), kwargs))


@pytest.mark.parametrize("kind", EFFECTS, ids=lambda kind: kind.__name__)
def test_effect_plays_once_tinted_and_dies(assets, kind):
    vfx = VfxLibrary(assets)
    red = (214, 68, 52)
    effect = kind(vfx, Vector2(300, 400), 120, 0.3, red, -1)
    assert isinstance(effect, FrameEffect) and effect.frames
    renderer = RecordingRenderer()
    effect.update(0.1, FakeWorld())
    effect.draw(renderer, Vector2(10, 20))
    assert len(renderer.images) == 1
    assert renderer.images[0][2]["tint"] == red and renderer.images[0][2]["flip_x"]
    effect.update(0.3, FakeWorld())
    assert not effect.alive


@pytest.mark.parametrize("kind", EFFECTS, ids=lambda kind: kind.__name__)
def test_effect_without_texture_is_not_created_or_drawn(assets, kind, monkeypatch):
    vfx = VfxLibrary(assets)
    monkeypatch.setattr(VfxLibrary, "_optional", lambda self, path: None)
    assert kind.factory(120, 0.3, (255, 255, 255))(vfx, Vector2(0, 0), 1) is None
    effect = kind(vfx, Vector2(0, 0), 120, 0.3, (255, 255, 255))
    renderer = RecordingRenderer()
    effect.draw(renderer, Vector2(0, 0))
    assert renderer.images == []


@pytest.mark.parametrize("kind", EFFECTS, ids=lambda kind: kind.__name__)
def test_factory_builds_the_effect_for_world_impact(assets, kind):
    vfx = VfxLibrary(assets)
    effect = kind.factory(120, 0.3, (255, 214, 120))(vfx, Vector2(5, 6), 1)
    assert isinstance(effect, kind) and effect.position == Vector2(5, 6)


# ---------------------------------------------------------------------- el tigre



DT = Config.FIXED_DT


class TigerRig_:
    '''Un tigre sobre un mundo falso, con su jugador delante, su audio y su feedback conectados.'''

    def __init__(self, assets, sounds, player_dx : float = 150.0) -> None:
        self.world = FakeWorld()
        _, self.player = make_player(assets)
        arena = ArenaBounds(0.0, 1600.0, 700.0)
        skeleton = Skeleton.load(TigerRig.spec(), assets, TT.HEIGHT)
        self.tiger = Tiger(Vector2(600, 700 - TT.BODY_SIZE[1]), skeleton, self.player, arena, random.Random(1))
        self.tiger.facing = 1
        self.player.position = Vector2(self.tiger.center.x + player_dx, 700 - self.player.rect.height)
        self.tiger.world = self.world
        self.world.entities.append(self.player)
        self.events : list[TigerEvent] = []
        self.tiger.subscribe(self.events.append)
        TigerAudio(sounds).bind(self.tiger)
        TigerFeedback().bind(self.tiger)

    def run(self, seconds : float) -> None:
        for _ in range(round(seconds / DT)):
            self.tiger.machine.update(DT)

    def presets(self) -> list:
        return [preset for preset, _, _ in self.world.impacts]


def test_swipe_emits_swiped_once_and_a_hit_gives_the_claw_feedback(assets, sounds):
    rig = TigerRig_(assets, sounds)
    rig.tiger.machine.change(Swipe())
    rig.run(TT.SWIPE_WINDUP + TT.SWIPE_ACTIVE + 0.05)
    assert rig.events.count(TigerEvent.SWIPED) == 1
    assert rig.events.count(TigerEvent.CLAW_HIT) == 1
    assert rig.presets() == [TigerFeedback.PRESETS[TigerEvent.SWIPED], TigerFeedback.PRESETS[TigerEvent.CLAW_HIT]]
    claw = TigerFeedback.PRESETS[TigerEvent.CLAW_HIT]
    assert (claw.freeze, claw.shake, claw.zoom_punch) == (0.1, 0.45, 0.08)
    assert rig.player.controller.push_velocity.x == pytest.approx(TT.CLAW_RECOIL[0])
    assert SoundCue.CLAW_SWIPE in sounds.played and SoundCue.TIGER_GROWL in sounds.played


def test_a_missed_swipe_swings_without_claw_hit(assets, sounds):
    rig = TigerRig_(assets, sounds, player_dx=900.0)
    rig.tiger.machine.change(Swipe())
    rig.run(TT.SWIPE_WINDUP + TT.SWIPE_ACTIVE + 0.05)
    assert TigerEvent.SWIPED in rig.events and TigerEvent.CLAW_HIT not in rig.events
    assert rig.presets() == [TigerFeedback.PRESETS[TigerEvent.SWIPED]]
    assert rig.player.controller.push_velocity.x == 0


def test_charge_and_crash_emit_events_with_sound_and_quake(assets, sounds):
    rig = TigerRig_(assets, sounds, player_dx=900.0)
    rig.tiger.machine.change(Charge(rig.player.center.x))
    rig.run(0.1)
    assert rig.events == [TigerEvent.CHARGED]
    rig.tiger.body.contacts.right = True
    rig.run(0.05)
    assert rig.events == [TigerEvent.CHARGED, TigerEvent.CRASHED]
    assert rig.presets() == [TigerFeedback.PRESETS[TigerEvent.CHARGED], TigerFeedback.PRESETS[TigerEvent.CRASHED]]
    assert TigerFeedback.PRESETS[TigerEvent.CRASHED].quake == pytest.approx(0.4)
    assert sounds.played == [SoundCue.TIGER_RUN, SoundCue.HEAVY_CRASH]


def test_landing_a_pounce_shakes_and_thuds(assets, sounds):
    rig = TigerRig_(assets, sounds, player_dx=900.0)
    rig.tiger.machine.change(Leap(rig.player.center.x, TT.POUNCE_JUMP_SPEED, harmful=True))
    rig.run(0.15)
    rig.tiger.body.contacts.down = True
    rig.run(0.02)
    assert TigerEvent.LANDED in rig.events
    assert TigerFeedback.PRESETS[TigerEvent.LANDED] in rig.presets()
    assert sounds.played == [SoundCue.HEAVY_LANDING]
    assert TigerFeedback.PRESETS[TigerEvent.LANDED].shake == pytest.approx(0.35)


def test_red_attacks_cannot_be_parried(assets, sounds):
    rig = TigerRig_(assets, sounds)
    rig.tiger.machine.change(Charge(rig.player.center.x))
    assert rig.tiger.strike.build_attack().parryable is False
    rig.tiger.machine.change(PounceWindup())
    rig.run(TT.POUNCE_WINDUP + 0.05)
    assert isinstance(rig.tiger.machine.state, Leap)
    assert rig.tiger.strike.build_attack().parryable is False
    rig.tiger.machine.change(Swipe())
    assert rig.tiger.strike.build_attack().parryable is True


def test_whispers_and_rising_pillars_are_announced_by_the_fight(assets):

    ts, cols = 32, 50
    grid = ["." * cols if row < 21 else "#" * cols for row in range(24)]
    vfx = VfxLibrary(assets)
    world = World(Background([]), Ground([TileLayer(grid, {"#": Material.invisible(solid=True)}, ts)]), vfx=vfx)
    arena = ArenaBounds(ts, (cols - 1) * ts, 21 * ts)
    _, player = make_player(assets)
    player.position = Vector2(300, arena.floor_y - player.rect.height)
    world.add(player)
    sprite = PillarSprite(assets, 500)
    xs = (338, 768, 1198)
    pillars = [Pillar(sprite, x, arena.floor_y, (30, 26, 34)) for x in xs]
    marks = [FloorMark(vfx, x, arena.floor_y) for x in xs]
    for entity in (*pillars, *marks):
        world.add(entity)
    fight = TigerFight(world, player, arena, 1180, Skeleton.load(TigerRig.spec(), assets, TT.HEIGHT),
                       Skeleton.load(WhispererRig.spec(), assets, TT.FIGURE_REST_HEIGHT), pillars, marks, random.Random(3))
    world.add_system(fight)
    seen : list[TigerEvent] = []
    fight.tiger.subscribe(seen.append)
    fight.tiger.health.damage(fight.tiger.health.maximum * 0.55)
    for _ in range(round(14.0 / DT)):
        world.update(DT)
        if fight.phase == "susurros":
            player.position = Vector2(400, arena.floor_y - player.rect.height)
            player.body.velocity = Vector2(0, 0)
        if TigerEvent.WHISPERED in seen:
            break
    assert TigerEvent.ROARED in seen and TigerEvent.PILLARS_RISING in seen
    assert seen.index(TigerEvent.ROARED) < seen.index(TigerEvent.PILLARS_RISING) < seen.index(TigerEvent.WHISPERED)


# ---------------------------------------------------------------------- el cofre



class ChestRig_:
    '''El cofre de ``test_boss_chest`` con un audio espía y los impactos anotados (siguen aplicándose).'''

    def __init__(self, assets, player_x : float = 420.0, chest_x : float = 960.0) -> None:
        self.arena = Arena(assets, player_x, chest_x)
        self.sounds = RecordingSounds()
        self.events : list[ChestEvent] = []
        self.arena.chest.subscribe(self.events.append)
        ChestAudio(self.sounds).bind(self.arena.chest)
        self.impacts = []
        real = self.arena.world.impact

        def spy(preset, point, facing=1):
            self.impacts.append(preset)
            real(preset, point, facing)

        self.arena.world.impact = spy

    def seconds(self, amount : float) -> None:
        self.arena.steps(round(amount / DT))


def test_bite_announces_itself_with_sound_and_camera(assets):
    rig = ChestRig_(assets)
    rig.arena.chest.start_bite()
    rig.seconds(CT.BITE_WINDUP + 0.1)
    assert ChestEvent.BIT in rig.events
    assert ChestFeedback.PRESETS[ChestEvent.BIT] in rig.impacts
    assert ChestFeedback.PRESETS[ChestEvent.BIT].zoom_punch == pytest.approx(0.06)
    assert SoundCue.CHEST_BITE in rig.sounds.played


def test_coins_sound_on_throw_and_on_every_bounce(assets):
    rig = ChestRig_(assets)
    rig.arena.chest.start_coin_volley()
    rig.seconds(CT.COIN_TOSS_DELAY + 0.05)
    assert rig.events.count(ChestEvent.COINS_THROWN) == 1
    assert SoundCue.COINS_THROW in rig.sounds.played
    coin = rig.arena.of(CoinProjectile)[0]
    coin.position = Vector2(rig.arena.bounds.center_x, rig.arena.bounds.floor_y - 40)
    coin.body.velocity = Vector2(180, 220)
    rig.seconds(0.25)
    assert coin.bounces >= 1
    assert rig.sounds.played.count(SoundCue.COIN_BOUNCE) >= coin.bounces
    assert ChestFeedback.COIN_HIT in rig.impacts


def test_gem_rain_loops_the_tremor_for_the_whole_rain_and_then_stops(assets):
    rig = ChestRig_(assets)
    arena, sounds = rig.arena, rig.sounds
    arena.chest.start_gem_rain()
    rig.seconds(CT.GEM_RAIN_WINDUP + 0.05)
    gems = arena.of(GemDecoy)
    assert rig.events.count(ChestEvent.GEM_RAIN_STARTED) == 1 and len(gems) == CT.GEM_RAIN_COUNT
    assert sounds.looped == [SoundCue.GROUND_TREMOR] and sounds.open_loops == 1
    assert SoundCue.GEM_WHISTLE in sounds.played
    assert ChestFeedback.GEM_RAIN in rig.impacts
    rig.seconds(0.4)
    assert sounds.open_loops == 1 and arena.world.quaking > 0
    rig.seconds(1.5)
    assert not arena.of(GemDecoy)
    assert rig.events.count(ChestEvent.GEM_RAIN_ENDED) == 1
    assert sounds.open_loops == 0
    assert sounds.played.count(SoundCue.CRYSTAL_BREAK) == CT.GEM_RAIN_COUNT
    assert rig.impacts.count(ChestFeedback.GEM_IMPACT) == CT.GEM_RAIN_COUNT


def test_gem_rain_cut_short_by_clearing_the_hazards_stops_the_loop(assets):
    rig = ChestRig_(assets)
    rig.arena.chest.start_gem_rain()
    rig.seconds(CT.GEM_RAIN_WINDUP + 0.05)
    assert rig.sounds.open_loops == 1
    rig.arena.fight.clear_hazards()
    assert rig.events.count(ChestEvent.GEM_RAIN_ENDED) == 1
    assert rig.sounds.open_loops == 0
    assert SoundCue.CRYSTAL_BREAK not in rig.sounds.played


def test_the_player_dying_mid_rain_stops_the_loop(assets):
    rig = ChestRig_(assets)
    rig.arena.chest.start_gem_rain()
    rig.seconds(CT.GEM_RAIN_WINDUP + 0.05)
    assert rig.sounds.open_loops == 1
    health = rig.arena.player.health
    health.damage(health.current)
    assert not health.alive
    assert rig.sounds.open_loops == 0


def test_a_restarted_rain_leaves_one_loop_and_dissolving_closes_it(assets):
    rig = ChestRig_(assets)
    for _ in range(2):
        rig.arena.chest.start_gem_rain()
        rig.seconds(CT.GEM_RAIN_WINDUP + 0.05)
    assert rig.sounds.open_loops <= 1
    rig.arena.chest.emit(ChestEvent.DISSOLVED)
    assert rig.sounds.open_loops == 0


def test_phase_two_transforms_with_sound_and_a_single_shake(assets):
    rig = ChestRig_(assets)
    rig.arena.steps(2)
    rig.arena.chest.machine.change(PhaseTwoTransform())
    assert ChestEvent.PHASE_TWO in rig.events
    assert SoundCue.TRANSFORMATION in rig.sounds.played
    assert ChestFeedback.PRESETS[ChestEvent.PHASE_TWO] in rig.impacts
    assert rig.arena.world.trauma == pytest.approx(ChestFeedback.PRESETS[ChestEvent.PHASE_TWO].shake)


def test_defeat_plays_the_defeat_cue_and_the_final_impact(assets):
    rig = ChestRig_(assets)
    rig.arena.chest.machine.change(ChestDissolve())
    rig.seconds(CT.DISSOLVE_TIME + 0.2)
    assert ChestEvent.DISSOLVED in rig.events
    assert SoundCue.BOSS_DEFEAT in rig.sounds.played
    assert ChestFeedback.PRESETS[ChestEvent.DISSOLVED] in rig.impacts


# ---------------------------------------------------------------------- la rana


class FrogRig_:
    '''Una rana sobre el suelo real de ``test_boss_frog``, con su audio espía y los impactos anotados.'''

    def __init__(self, assets, player_x : float = 330.0) -> None:
        self.world, self.arena = _world(assets)
        self.player = _player(assets, RecordingInput(), player_x, self.arena.floor_y)
        self.world.add(self.player)
        self.frog = _frog(assets, self.world, self.arena, self.player, 700.0)
        self.sounds = RecordingSounds()
        self.events : list[FrogEvent] = []
        self.frog.subscribe(self.events.append)
        FrogAudio(self.sounds).bind(self.frog)
        FrogFeedback().bind(self.frog)
        self.impacts = []
        real = self.world.impact

        def spy(preset, point, facing=1):
            self.impacts.append(preset)
            real(preset, point, facing)

        self.world.impact = spy
        self.world.update(DT)

    def seconds(self, amount : float) -> None:
        for _ in range(round(amount / DT)):
            self.world.update(DT)


def test_tongue_lash_sounds_and_splashes(assets):
    rig = FrogRig_(assets, player_x=520.0)
    rig.frog.machine.change(TongueAttack())
    rig.seconds(FT.TONGUE_WINDUP + 0.1)
    assert rig.events.count(FrogEvent.TONGUE_LASHED) == 1
    assert SoundCue.TONGUE in rig.sounds.played
    assert FrogFeedback.PRESETS[FrogEvent.TONGUE_LASHED] in rig.impacts


def test_slam_lands_with_two_sounds_quake_and_no_extra_shake(assets):
    rig = FrogRig_(assets)
    rig.frog.machine.change(SlamJump(rig.player.center.x))
    rig.seconds(2.0)
    assert rig.events.count(FrogEvent.SLAMMED) == 1
    assert SoundCue.HEAVY_LANDING in rig.sounds.played and SoundCue.WATER_SPLASH in rig.sounds.played
    slam = FrogFeedback.PRESETS[FrogEvent.SLAMMED]
    assert slam in rig.impacts and slam.quake == pytest.approx(0.3) and slam.zoom_punch > 0


def test_croak_has_its_cue_and_a_pulsing_zoom_out(assets):
    rig = FrogRig_(assets)
    rig.frog.machine.change(Croak())
    rig.seconds(FT.CROAK_WINDUP + 0.1)
    assert SoundCue.FROG_CROAK in rig.sounds.played
    assert FrogFeedback.PRESETS[FrogEvent.CROAKED] in rig.impacts
    assert FrogFeedback.PRESETS[FrogEvent.CROAKED].zoom_punch == pytest.approx(-0.03)


def test_tadpoles_bubble_and_pop(assets):
    rig = FrogRig_(assets)
    rig.frog.machine.change(SpawnTadpoles())
    rig.seconds(FT.TADPOLE_WINDUP + 0.1)
    tadpoles = [entity for entity in rig.world.entities if isinstance(entity, Tadpole)]
    assert len(tadpoles) == FT.TADPOLE_GROUP_SIZE
    assert SoundCue.BUBBLE in rig.sounds.played
    assert FrogFeedback.PRESETS[FrogEvent.TADPOLES_SPAWNED] in rig.impacts
    before = rig.impacts.count(FrogFeedback.TADPOLE_POP)
    tadpoles[0].health.damage(tadpoles[0].health.current)
    assert rig.impacts.count(FrogFeedback.TADPOLE_POP) == before + 1


def test_frog_defeat_plays_the_defeat_cue_and_the_final_impact(assets):
    rig = FrogRig_(assets)
    rig.frog.health.damage(rig.frog.health.maximum)
    assert FrogEvent.DIED in rig.events
    assert SoundCue.BOSS_DEFEAT in rig.sounds.played
    assert FrogFeedback.PRESETS[FrogEvent.DIED] in rig.impacts


# ---------------------------------------------------------------------- M2: el mapa de feedback del plan




@dataclass(frozen=True)
class Row:
    '''Una fila del mapa: el evento del jefe, quién lo oye y qué se espera de sonido, imagen y cámara.'''
    name : str
    audio : type
    feedback : type
    event : object
    cues : tuple[SoundCue, ...]
    own_vfx : bool = True           # la imagen sale del preset (efecto o partículas); False: la pone el código existente
    camera : bool = True            # el mapa pide cámara; False: la fila lleva "—"


ROWS = (
    Row("tigre zarpazo", TigerAudio, TigerFeedback, TigerEvent.SWIPED, (SoundCue.CLAW_SWIPE,), camera=False),
    Row("tigre zarpazo acierta", TigerAudio, TigerFeedback, TigerEvent.CLAW_HIT, ()),
    Row("tigre embestida", TigerAudio, TigerFeedback, TigerEvent.CHARGED, (SoundCue.TIGER_RUN,), camera=False),
    Row("tigre choque", TigerAudio, TigerFeedback, TigerEvent.CRASHED, (SoundCue.HEAVY_CRASH,)),
    Row("tigre aterrizaje", TigerAudio, TigerFeedback, TigerEvent.LANDED, (SoundCue.HEAVY_LANDING,)),
    Row("tigre rugido", TigerAudio, TigerFeedback, TigerEvent.ROARED, (SoundCue.TIGER_ROAR,)),
    Row("tigre pilares", TigerAudio, TigerFeedback, TigerEvent.PILLARS_RISING, (SoundCue.STONE_RUMBLE,)),
    Row("tigre derrotado", TigerAudio, TigerFeedback, TigerEvent.DISSOLVED, (SoundCue.BOSS_DEFEAT,), own_vfx=False),
    Row("cofre lluvia", ChestAudio, ChestFeedback, ChestEvent.GEM_RAIN_STARTED, (SoundCue.GEM_WHISTLE,), own_vfx=False),
    Row("cofre mordida", ChestAudio, ChestFeedback, ChestEvent.BIT, (SoundCue.CHEST_BITE,)),
    Row("cofre monedas", ChestAudio, ChestFeedback, ChestEvent.COINS_THROWN, (SoundCue.COINS_THROW,), camera=False),
    Row("cofre fase 2", ChestAudio, ChestFeedback, ChestEvent.PHASE_TWO, (SoundCue.TRANSFORMATION,), own_vfx=False),
    Row("cofre derrotado", ChestAudio, ChestFeedback, ChestEvent.DISSOLVED, (SoundCue.BOSS_DEFEAT,), own_vfx=False),
    Row("rana lengua", FrogAudio, FrogFeedback, FrogEvent.TONGUE_LASHED, (SoundCue.TONGUE,), camera=False),
    Row("rana aplastar", FrogAudio, FrogFeedback, FrogEvent.SLAMMED, (SoundCue.HEAVY_LANDING, SoundCue.WATER_SPLASH)),
    Row("rana croar", FrogAudio, FrogFeedback, FrogEvent.CROAKED, (SoundCue.FROG_CROAK,), own_vfx=False),
    Row("rana renacuajos", FrogAudio, FrogFeedback, FrogEvent.TADPOLES_SPAWNED, (SoundCue.BUBBLE,), camera=False),
    Row("rana derrotada", FrogAudio, FrogFeedback, FrogEvent.DIED, (SoundCue.BOSS_DEFEAT,), own_vfx=False),
)
CAMERA_FIELDS = ("shake", "quake", "freeze", "zoom_punch")


def has_camera(preset : ImpactPreset) -> bool:
    return any(getattr(preset, field) for field in CAMERA_FIELDS)


@pytest.mark.parametrize("row", ROWS, ids=lambda row: row.name)
def test_every_row_of_the_map_has_sound_vfx_and_camera(row):
    assert set(row.cues) <= set(row.audio.CUES.get(row.event, ()))
    preset = row.feedback.PRESETS[row.event]
    extras = row.feedback.EXTRAS.get(row.event, ())
    if row.own_vfx:
        assert preset.effect is not None or preset.burst is not None or extras
    assert has_camera(preset) == row.camera


def test_projectile_presets_cover_the_gem_and_coin_rows():
    assert ChestFeedback.GEM_IMPACT.effect is not None and ChestFeedback.GEM_IMPACT.burst is not None
    assert has_camera(ChestFeedback.GEM_IMPACT) and ChestFeedback.GEM_RAIN.quake > 0
    assert ChestFeedback.COIN_HIT.effect is not None and not has_camera(ChestFeedback.COIN_HIT)
    assert FrogFeedback.TADPOLE_POP.effect is not None
    assert SoundCue.GEM_WHISTLE in ChestAudio.CUES[ChestEvent.GEM_RAIN_STARTED]
    assert SoundCue.CRYSTAL_BREAK in ChestAudio.CUES[ChestEvent.GEM_BROKE]
    assert SoundCue.COIN_BOUNCE in ChestAudio.CUES[ChestEvent.COIN_BOUNCED]
    assert SoundCue.WHISPER in TigerAudio.CUES[TigerEvent.WHISPERED]


def test_every_boss_attack_event_has_a_sound():
    for event in (TigerEvent.SWIPED, TigerEvent.CHARGED, TigerEvent.CRASHED, TigerEvent.LANDED, TigerEvent.PILLARS_RISING):
        assert TigerAudio.CUES[event]
    for event in (ChestEvent.GEM_RAIN_STARTED, ChestEvent.BIT, ChestEvent.COINS_THROWN):
        assert ChestAudio.CUES[event]
    for event in (FrogEvent.TONGUE_LASHED, FrogEvent.SLAMMED, FrogEvent.TADPOLES_SPAWNED):
        assert FrogAudio.CUES[event]


@pytest.mark.parametrize("audio", (TigerAudio, ChestAudio, FrogAudio))
def test_every_cue_of_the_bosses_exists_on_disk(audio):
    for cues in audio.CUES.values():
        for cue in cues:
            assert (Config.ASSETS_DIR / SoundLibrary.path(cue)).is_file(), cue
    tremor = SoundLibrary.path(SoundCue.GROUND_TREMOR)
    assert (Config.ASSETS_DIR / tremor).is_file()


@pytest.mark.parametrize("accessor", ("claw", "spark", "ground_wave", "ground_crack", "splash"))
def test_every_texture_used_by_the_effects_exists(assets, accessor):
    assert getattr(VfxLibrary(assets), accessor)(120) is not None


def test_speed_lines_texture_exists(assets):
    assert VfxLibrary(assets).speed_lines() is not None


def test_bosses_run_silent_without_sound_files(display, tmp_path):
    silent = SoundLibrary(AssetManager(tmp_path))
    chest_audio = ChestAudio(silent)
    for event in ChestEvent:
        chest_audio._on_event(event)
    assert chest_audio.tremor is None
    for event in TigerEvent:
        TigerAudio(silent)._on_event(event)
    for event in FrogEvent:
        FrogAudio(silent)._on_event(event)
