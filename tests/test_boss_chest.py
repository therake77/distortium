'''El jefe 2: el cofre, sus proyectiles, su pelea y el piso 2 (portado de feat/combate-rapido).'''
from __future__ import annotations

import pygame
import pytest
from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_cue import SoundCue
from distortium.bosses.chest.chest import MirrorChest
from distortium.bosses.chest.chest_audio import ChestAudio
from distortium.bosses.chest.chest_clips import ChestClips
from distortium.bosses.chest.chest_fight import ChestFight
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_sprites import ChestSprites
from distortium.bosses.chest.chest_states import ChestStunned
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.coin import CoinProjectile
from distortium.bosses.chest.gem_decoy import GemDecoy, GemMark
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.challenges.challenge import ChallengeCatalog
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult, Team, WaveReaction
from distortium.entities.effects import MistEffect
from distortium.entities.parry import ParryEvent
from distortium.entities.perfect_chord import PerfectChord
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_two_arena import BossTwoArenaLevel
from distortium.levels.floor_two import FloorTwoLevel
from distortium.levels.level_events import ArenaLocked, CheckpointReached, LevelCompleted, PlayerDied
from distortium.levels.level_registry import LevelRegistry
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.config import Config
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material
from tests.conftest import RecordingSounds

DT = Config.FIXED_DT


class Keys:
    '''Teclado falso: ``down`` son las teclas apretadas (se lee por código de tecla, como ``pygame.key.get_pressed``).'''

    def __init__(self) -> None:
        self.down : set[int] = set()

    def __getitem__(self, key : int) -> bool:
        return key in self.down

    def source(self) -> Keys:
        return self


def quiet_input() -> InputState:
    return InputState(source=Keys().source, mouse_source=lambda: (False, False, False), pointer_source=lambda: (0, 0))


class Arena:
    '''Una arena de prueba con el cofre y el jugador, sin nivel.'''

    def __init__(self, assets, player_x : float, chest_x : float, sounds=None) -> None:
        ts, cols, rows, floor_row = 32, 48, 22, 19
        grid = [("C" + "." * (cols - 2) + "C") if y < floor_row else "#" * cols for y in range(rows)]
        solid = Material.invisible(solid=True)
        self.world = World(Background([]), Ground([TileLayer(grid, {"#": solid, "C": solid}, ts)]), vfx=VfxLibrary(assets))
        self.bounds = ArenaBounds(ts, (cols - 1) * ts, floor_row * ts)
        self.keys = Keys()
        self.input = InputState(source=self.keys.source, mouse_source=lambda: (False, False, False),
                                pointer_source=lambda: (0, 0))
        self.player = Player(Vector2(player_x, self.bounds.floor_y - Player.BODY_HEIGHT), ProfessorAppearance.load(assets),
                             self.input, sounds=sounds)
        self.world.add(self.player)
        skeleton = Skeleton.load(ChestRig.spec(), assets, T.HEIGHT)
        self.fight = ChestFight(self.world, self.player, self.bounds, chest_x, skeleton, ChestSprites.load(assets))
        self.world.add_system(self.fight)
        self.chest = self.fight.chest

    def steps(self, n : int = 1) -> None:
        for _ in range(n):
            self.input.update()
            self.world.update(DT)

    def tap(self, key : int) -> None:
        self.keys.down.add(key)
        self.steps()
        self.keys.down.discard(key)

    def of(self, kind) -> list:
        return [entity for entity in self.world.entities if isinstance(entity, kind)]


def pearl_attack(arena : Arena, damage : int) -> Attack:
    return Attack(origin=arena.chest.pearl_point(), damage=damage, source=arena.player)


# ---------------------------------------------------------------------- rig y clips

def test_rig_comes_from_the_pack_with_paw_contacts(assets):
    by_name = {bone.name: bone for bone in ChestRig.spec().bones}
    for paw in (ChestRig.FRONT_PAW_NEAR, ChestRig.FRONT_PAW_FAR, ChestRig.REAR_PAW_NEAR, ChestRig.REAR_PAW_FAR):
        assert by_name[paw].contacts
    assert not by_name[ChestRig.CROWN_F2].measured
    clips = ChestClips.all()
    assert {ChestClips.IDLE, ChestClips.OPEN, ChestClips.BITE_WINDUP, ChestClips.BITE, ChestClips.GEM_RAIN,
            ChestClips.PHASE2, ChestClips.STUNNED, ChestClips.DISSOLVE} <= set(clips)


def test_pearl_sits_inside_the_chest(assets):
    arena = Arena(assets, 400, 900)
    arena.steps(2)
    pearl = arena.chest.pearl_point()
    box = arena.chest.rect.inflate(40, 40)
    assert box.collidepoint(pearl.x, pearl.y)
    assert pearl.y < arena.bounds.floor_y


# ---------------------------------------------------------------------- lo verdadero resuena

def test_closed_chest_ignores_everything_but_resonant_attacks(assets):
    arena = Arena(assets, 400, 900)
    arena.steps(2)
    chest = arena.chest
    assert not chest.pearl_exposed
    assert chest.hurtbox == chest.rect
    start = chest.health.current
    assert chest.receive_hit(pearl_attack(arena, 2)) is HitResult.IGNORED
    assert chest.health.current == start
    resonant = Attack(origin=chest.pearl_point(), damage=2, resonant=True, parryable=False, source=arena.player)
    assert chest.receive_hit(resonant).landed
    assert chest.health.current == start - 2


def test_open_chest_only_exposes_the_pearl(assets):
    arena = Arena(assets, 400, 900)
    chest = arena.chest
    chest.open_window(5.0)
    arena.steps(2)
    assert chest.pearl_exposed
    assert chest.hurtbox == chest.pearl_rect()
    assert chest.hurtbox.width == 2 * round(T.PEARL_HIT_RADIUS)
    start = chest.health.current
    assert chest.receive_hit(pearl_attack(arena, 2)) is HitResult.DAMAGED
    assert chest.health.current == start - 2


def test_striking_the_closed_chest_sounds_dull(assets, sounds):
    arena = Arena(assets, 400, 700, sounds=sounds)
    chest = arena.chest
    arena.steps(2)
    arena.player.position = Vector2(chest.rect.left - arena.player.rect.width - 20, arena.player.position.y)
    arena.player.facing = 1
    arena.steps(2)
    start = chest.health.current
    arena.tap(pygame.K_x)
    arena.steps(30)
    assert chest.health.current == start
    assert SoundCue.DULL_HIT in sounds.played


def test_weapon_on_the_exposed_pearl_damages(assets):
    arena = Arena(assets, 400, 900)
    chest = arena.chest
    chest.open_window(5.0)
    arena.steps(2)
    pearl = chest.pearl_point()
    player = arena.player
    player.position = Vector2(pearl.x - player.rect.width - 30, pearl.y - Player.BODY_HEIGHT / 2)
    player.facing = 1
    start = chest.health.current
    arena.tap(pygame.K_x)
    arena.steps(40)
    assert chest.health.current < start


# ---------------------------------------------------------------------- mordida, gemas y monedas

def test_parrying_the_bite_stuns_and_opens_the_chest(assets, sounds):
    arena = Arena(assets, 700, 820)
    chest, player = arena.chest, arena.player
    ChestAudio(sounds).bind(chest)
    parries : list[ParryEvent] = []
    player.parry.subscribe(parries.append)
    chest.start_bite()
    arena.steps()
    assert SoundCue.GOLDEN_CHIME in sounds.played
    player.position = Vector2(chest.rect.left - player.rect.width - 12, arena.bounds.floor_y - Player.BODY_HEIGHT)
    player.facing = 1
    arena.steps(max(1, round(T.BITE_WINDUP / DT) - 2))
    arena.tap(pygame.K_c)
    arena.steps(8)
    assert ParryEvent.SUCCEEDED in parries
    assert chest.machine.is_in(ChestStunned)
    assert chest.pearl_exposed


def test_gem_rain_warns_red_marks_the_floor_and_hurts(assets):
    arena = Arena(assets, 420, 960)
    chest, player = arena.chest, arena.player
    sounds = RecordingSounds()
    ChestAudio(sounds).bind(chest)
    chest.start_gem_rain()
    arena.steps()
    assert SoundCue.RED_DISSONANCE in sounds.played
    arena.steps(round((T.GEM_RAIN_WINDUP + 0.05) / DT))
    gems, marks = arena.of(GemDecoy), arena.of(GemMark)
    assert len(gems) == T.GEM_RAIN_COUNT
    assert len(marks) == len(gems)
    assert abs(gems[0].center.x - player.center.x) < 2           # la primera cae sobre el jugador
    assert gems[0].receive_hit(Attack(origin=gems[0].center, damage=1)) is HitResult.IGNORED
    hp = player.health.current
    gems[0].position = Vector2(player.position)
    arena.steps(2)
    assert player.health.current == hp - 1
    assert not gems[0].alive and not gems[0].mark.alive


def test_coins_bounce_and_the_wave_deflects_them(assets):
    arena = Arena(assets, 420, 960)
    chest = arena.chest
    chest.start_coin_volley()
    arena.steps(round((T.COIN_TOSS_DELAY + 0.05) / DT))
    coins = arena.of(CoinProjectile)
    assert len(coins) == T.COIN_COUNT
    coin = coins[0]
    coin.position = Vector2(arena.bounds.center_x, arena.bounds.floor_y - 40)
    coin.body.velocity = Vector2(180, 220)
    arena.steps(30)
    assert coin.bounces >= 1
    assert coin.receive_hit(Attack(damage=1)) is HitResult.IGNORED
    vx = coin.body.velocity.x
    reaction = coin.react_to_wave(Attack(origin=Vector2(0, 0), ranged=True), arena.world)
    assert reaction is WaveReaction.DEFLECTED
    assert coin.deflected and coin.team is Team.NEUTRAL
    assert coin.body.velocity.x == pytest.approx(-vx)


def test_parried_coin_flies_off_and_never_hurts_the_chest(assets):
    arena = Arena(assets, 420, 960)
    chest, player = arena.chest, arena.player
    chest.start_coin_volley()
    arena.steps(round((T.COIN_TOSS_DELAY + 0.05) / DT))
    coin = arena.of(CoinProjectile)[0]
    coin.position = Vector2(player.rect.right + 4, player.rect.centery - 8)
    coin.body.velocity = Vector2(-240, 0)
    player.facing = 1
    arena.tap(pygame.K_c)
    arena.steps(4)
    assert coin.deflected
    chest.open_window(3.0)
    hp = chest.health.current
    coin.position = Vector2(chest.pearl_point())
    arena.steps(10)
    assert chest.health.current == hp


def test_perfect_chord_stuns_and_hurts_the_closed_chest(assets):
    arena = Arena(assets, 700, 900)
    chest = arena.chest
    arena.steps(2)
    hp = chest.health.current
    arena.world.add(PerfectChord(Vector2(chest.center), arena.player))
    arena.steps(2)
    assert chest.health.current == hp - Config.CHORD_DAMAGE
    assert chest.machine.is_in(ChestStunned)


# ---------------------------------------------------------------------- fases y final

def test_phase_two_crowns_the_chest_and_brings_the_mirror(assets):
    arena = Arena(assets, 300, 1100)
    chest, fight = arena.chest, arena.fight
    assert ChestRig.CROWN_F2 in chest.skeleton_visual.hidden
    chest.open_window(2.0)
    chest.receive_hit(pearl_attack(arena, int(T.MAX_HEALTH * (1 - T.PHASE_TWO_AT)) + 1))
    arena.steps(4)
    assert ChestRig.CROWN_F2 not in chest.skeleton_visual.hidden
    assert fight.phase == "espejo"
    mirrors = arena.of(MirrorChest)
    assert len(mirrors) == 1
    mirror = mirrors[0]
    center = arena.bounds.center_x
    assert (chest.center.x - center) * (mirror.center.x - center) < 0
    assert mirror.receive_hit(Attack(origin=mirror.center, damage=5)) is HitResult.IGNORED
    arena.steps(round((T.MIRROR_SWAP_TIME - 0.05) / DT))
    chest_x, mirror_x = chest.center.x, mirror.center.x
    arena.steps(round(0.15 / DT))
    assert abs(chest.center.x - mirror_x) < 25
    assert abs(mirror.center.x - chest_x) < 25


def test_last_breath_then_victory(assets):
    arena = Arena(assets, 300, 1100)
    chest, fight = arena.chest, arena.fight
    assert fight.info.name == "El Cofre" and fight.info.proverb == "买椟还珠"
    assert fight.boss_fraction == pytest.approx(1.0)
    chest.open_window(2.0)
    chest.receive_hit(pearl_attack(arena, int(T.MAX_HEALTH * 0.55)))
    arena.steps(round((T.PHASE2_TIME + 0.1) / DT))
    chest.open_window(2.0)
    chest.health.invulnerability.stop()
    target = max(1, int(T.MAX_HEALTH * T.LAST_BREATH_AT))
    chest.receive_hit(pearl_attack(arena, int(chest.health.current) - target))
    arena.steps(round((T.MIRROR_VANISH_TIME + 0.05) / DT))
    assert fight.phase == "ultimo_aliento"
    assert chest.pearl_exposed
    for part in (ChestRig.CROWN_F2, ChestRig.TEETH_UPPER, ChestRig.TEETH_LOWER):
        assert part in chest.skeleton_visual.hidden
    assert not any(mirror.alive for mirror in arena.of(MirrorChest))
    chest.health.invulnerability.stop()
    chest.receive_hit(pearl_attack(arena, int(chest.health.current) + 1))
    arena.steps(10)
    assert fight.finished and not fight.cleared
    assert arena.of(MistEffect)
    arena.steps(round((T.DISSOLVE_TIME + 0.2) / DT))
    assert fight.cleared
    assert fight.boss_fraction == 0.0


# ---------------------------------------------------------------------- registro, catálogo y niveles

def test_floor_two_and_its_arena_are_registered():
    assert {"piso2", "jefe2"} <= set(LevelRegistry.names())
    order = Config.LEVEL_ORDER
    assert order.index("piso2") == order.index("piso1") + 1
    challenge = ChallengeCatalog.get("cofre")
    assert challenge.level == "jefe2"


def test_floor_two_plays_through_without_drawing_by_code(assets, monkeypatch):
    keys = Keys()
    inp = InputState(source=keys.source, mouse_source=lambda: (False, False, False), pointer_source=lambda: (0, 0))
    level = FloorTwoLevel(assets, inp)
    events = []
    level.events.subscribe(events.append)
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "piso2")
    try:
        for _ in range(300):
            inp.update()
            level.world.update(DT)

        def forbid(*_args, **_kwargs):
            raise AssertionError("el arte es de archivos: nada de pygame.draw al dibujar")

        for name in ("rect", "polygon", "line", "lines", "circle", "ellipse", "arc"):
            monkeypatch.setattr(pygame.draw, name, forbid)
        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, Vector2(0, 0))
        renderer.end_frame()

        level.player.position = Vector2(level.arena_entry_x + 40, level.player.position.y)
        for _ in range(4):
            inp.update()
            level.world.update(DT)
        assert any(isinstance(e, ArenaLocked) for e in events)
        assert any(isinstance(e, CheckpointReached) for e in events)
        fight = level.arena.fight
        assert isinstance(fight, ChestFight)
        assert level.hud.boss is fight
        chest = fight.chest
        chest.open_window(2.0)
        chest.receive_hit(Attack(origin=chest.pearl_point(), damage=T.MAX_HEALTH + 5))
        for _ in range(round((T.DISSOLVE_TIME + 2.0) / DT)):
            inp.update()
            level.world.update(DT)
        assert any(isinstance(e, LevelCompleted) for e in events)
        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, Vector2(level.arena.rect.left, 0))
        renderer.end_frame()
    finally:
        renderer.close()


def test_player_death_on_floor_two_is_reported(assets):
    inp = quiet_input()
    level = FloorTwoLevel(assets, inp)
    events = []
    level.events.subscribe(events.append)
    level.player.health.damage(level.player.health.maximum)
    for _ in range(200):
        inp.update()
        level.world.update(DT)
    assert any(isinstance(e, PlayerDied) for e in events)


def test_boss_two_arena_locks_at_once_and_draws(assets):
    inp = quiet_input()
    level = BossTwoArenaLevel(assets, inp)
    events = []
    level.events.subscribe(events.append)
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "jefe2")
    try:
        for _ in range(120):
            inp.update()
            level.world.update(DT)
            renderer.begin_frame((0, 0, 0))
            level.world.draw(renderer, Vector2(0, 0))
            renderer.end_frame()
        assert any(isinstance(e, ArenaLocked) for e in events)
        assert isinstance(level.fight, ChestFight)
        assert level.hud.boss is level.fight
    finally:
        renderer.close()


def test_chest_balance_contract(assets):
    assert T.OPEN_TIME_F2 >= 2.0
    assert T.MIRROR_OPACITY <= 0.65
    assert T.MAX_HEALTH == 23
    arena = Arena(assets, 400, 900)
    chest = arena.chest
    combo = (
        Config.WEAPON_DAMAGE,
        Config.WEAPON_DAMAGE,
        Config.WEAPON_SLAM_DAMAGE,
        Config.WEAPON_FINISH_DAMAGE,
    )
    hits = 0
    while chest.health.alive and hits < 20:
        if not chest.pearl_exposed:
            chest.open_window(2.0)
        chest.health.invulnerability.stop()
        result = chest.receive_hit(pearl_attack(arena, combo[hits % len(combo)]))
        assert result.landed
        hits += 1
    assert hits <= 14
    assert not chest.health.alive
