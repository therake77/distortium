'''El principio y el final de la pelea del jefe 3: el fondo de la luna rota que toma la arena, el destello de la
rotura, el resplandor al vencer a la rana (que cubre la pantalla y completa el nivel una sola vez, y de ahí a las
viñetas de la mañana), los oyentes de los pedazos (sonido y cámara) y la red de seguridad del flujo.'''
import random

import pygame
import pytest
from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_cue import SoundCue
from distortium.bosses.frog.broken_moon_backdrop import BackdropEvent, BrokenMoonBackdrop
from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_audio import MoonAudio
from distortium.bosses.frog.moon_feedback import MoonFeedback
from distortium.bosses.frog.moon_shard import ShardState
from distortium.challenges.records import ChallengeRecords
from distortium.entities.attack import Attack
from distortium.entities.player import Player
from distortium.game import Game
from distortium.levels.boss_three_arena import BossThreeArenaLevel
from distortium.levels.floor_three import FloorThreeLevel
from distortium.levels.level_events import LevelCompleted, PlayerDied
from distortium.scenes.fade_transition import FadeTransition
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.main_menu_scene import MainMenuScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.config import Config
from distortium.world.fall_zone import FallZone
from tests.test_boss_frog import DT, RecordingInput, RecordingRenderer, _player, _steps, moon_world
from tests.test_ui_flow import Driver


def _kill(frog, hitter, damage : int = 999) -> None:
    frog.health.invulnerability.stop()
    frog.receive_hit(Attack(origin=hitter.center, source=hitter, damage=damage))


def _fight_with_backdrop(assets):
    '''La pelea sobre la luna con el fondo y el vacío conectados, sin nivel.'''
    world, field, arena = moon_world(assets)
    backdrop = BrokenMoonBackdrop.load(assets)
    backdrop.reveal(instant=True)
    world.background.layers.append(backdrop)
    world.hud.layers.append(backdrop.overlay)
    player = _player(assets, RecordingInput(), field.entry.center_x - 12.0, field.entry.surface_y)
    world.add(player)
    void = FallZone(player, field.void_y)
    world.add_system(void)
    fight = FrogFight(world, player, arena, field.throne.center_x + 120.0, Skeleton.load(FrogRig.spec(), assets, T.HEIGHT),
                      FrogSprites.load(assets), field, random.Random(5), backdrop, void)
    world.add_system(fight)
    return world, field, player, fight, backdrop, void


def _arena_level(assets, entered : bool = True):
    '''El piso 3 con el jugador ya cruzando la entrada de la arena (la pelea empezó) o todavía en el pasillo.'''
    level = FloorThreeLevel(assets, RecordingInput())
    arena = level.arena
    level.player.position = Vector2(arena.rect.left - 300.0, arena.bounds.floor_y - Player.BODY_HEIGHT)
    _steps(level.world, 60)
    if entered:
        level.player.position = Vector2(arena.entry_x + 20.0, arena.bounds.floor_y - Player.BODY_HEIGHT)
        _steps(level.world, 2)
    return level


# ---------------------------------------------------------------------- el fondo toma la arena

def test_backdrop_covers_the_visible_scene_with_margin(assets):
    backdrop = BrokenMoonBackdrop.load(assets)
    backdrop.reveal(instant=True)
    for logical in (Vector2(1280, 720), Vector2(1700, 956), Vector2(900, 506)):         # sin zoom, alejado y acercado
        renderer = RecordingRenderer()
        renderer.size = Vector2(1280, 720)
        renderer.logical_size = logical
        backdrop.draw(renderer, backdrop.anchor)
        image, position, _ = renderer.images[0]
        assert position.x <= 0 and position.x + image.get_width() >= logical.x
        assert position.y <= 0 and position.y + image.get_height() >= logical.y
        assert backdrop.moon_logical is not None and 0 < backdrop.moon_logical.x < logical.x
    assert not renderer.rects                                         # el fondo es la imagen, no un rectángulo


def test_backdrop_has_life_and_draws_only_images(assets):
    backdrop = BrokenMoonBackdrop.load(assets)
    backdrop.reveal(instant=True)
    first = RecordingRenderer()
    backdrop.draw(first, backdrop.anchor)
    backdrop.update(6.0)
    second = RecordingRenderer()
    backdrop.draw(second, backdrop.anchor)
    assert first.images[0][1] != second.images[0][1]                  # el vaivén lento lo movió
    glow = [entry for entry in second.images if entry[2].get("blend") is not None]
    assert glow and all(entry[2]["blend"].name == "ADD" for entry in glow)    # y un brillo suave sumado en la luna
    assert not second.rects
    for camera in (backdrop.anchor + Vector2(4000, 3000), backdrop.anchor - Vector2(4000, 3000)):
        far = RecordingRenderer()
        backdrop.draw(far, camera)
        image, position, _ = far.images[0]
        assert position.x <= 0 and position.x + image.get_width() >= 1280        # el parallax no deja bordes
        assert position.y <= 0 and position.y + image.get_height() >= 720


def test_backdrop_is_invisible_until_it_takes_the_arena(assets):
    level = _arena_level(assets, entered=False)
    backdrop = level.arena.backdrop
    assert level.world.background.layers[-1] is backdrop and backdrop.level == 0.0 and not backdrop.visible
    assert backdrop.overlay not in level.world.hud.layers
    renderer = RecordingRenderer()
    backdrop.draw(renderer, Vector2(0, 0))
    assert not renderer.images                                        # el pasillo conserva su fondo

    level.player.position = Vector2(level.arena.entry_x + 20.0, level.arena.bounds.floor_y - Player.BODY_HEIGHT)
    _steps(level.world, 2)
    assert level.encounter.fight is not None and backdrop.target == 1.0 and backdrop.visible
    assert level.world.hud.layers[-1] is backdrop.overlay             # su luz va por delante de todo (la interfaz incluida)
    _steps(level.world, int(T.BACKDROP_FADE_TIME / DT) + 5)
    assert backdrop.level == 1.0
    renderer = RecordingRenderer()
    level.world.background.draw(renderer, Vector2(1300, 200))
    assert any(entry[0].get_size()[0] >= 1280 for entry in renderer.images[-3:])     # y ahora la dibuja la última


def test_backdrop_is_there_from_the_start_in_the_challenge_and_after_a_respawn(assets):
    challenge = BossThreeArenaLevel(assets, RecordingInput())
    assert challenge.world.background.layers[-1] is challenge.arena.backdrop and challenge.arena.backdrop.level == 1.0

    first = FloorThreeLevel(assets, RecordingInput())
    from distortium.scenes.game_session import GameSession
    session = GameSession("piso3")
    session.reach_checkpoint(Vector2(first.encounter.checkpoint))
    respawn = FloorThreeLevel(assets, RecordingInput(), session)
    respawn.world.update(DT)
    backdrop = respawn.arena.backdrop
    assert backdrop.level == 1.0 and backdrop.flash_level == 0.0        # el encierro instantáneo: sin destello


# ---------------------------------------------------------------------- la rotura

def test_shatter_flashes_once_and_shakes_the_camera(assets):
    level = _arena_level(assets, entered=False)
    backdrop = level.arena.backdrop
    seen = []
    backdrop.subscribe(seen.append)
    level.world.take_trauma()
    level.player.position = Vector2(level.arena.entry_x + 20.0, level.arena.bounds.floor_y - Player.BODY_HEIGHT)
    level.world.update(DT)
    level.world.update(DT)
    assert seen == [BackdropEvent.SHATTERED] and backdrop.flash_level > 0.9
    assert level.world.take_trauma() >= 0.59             # el temblor de siempre, ahora por el oyente
    renderer = RecordingRenderer()
    backdrop.overlay.draw(renderer, Vector2(0, 0))
    assert renderer.rects and renderer.rects[0][1][3] > 150            # destello claro y fuerte
    _steps(level.world, int(T.SHATTER_FLASH_TIME / DT) + 5)
    assert backdrop.flash_level == 0.0
    renderer = RecordingRenderer()
    backdrop.overlay.draw(renderer, Vector2(0, 0))
    assert not renderer.rects                                           # apagado


def test_instant_shatter_has_no_flash_or_event(assets):
    backdrop = BrokenMoonBackdrop.load(assets)
    seen = []
    backdrop.subscribe(seen.append)
    backdrop.shatter(instant=True)
    assert not seen and backdrop.flash_level == 0.0


# ---------------------------------------------------------------------- el resplandor

def test_flare_grows_until_the_screen_is_covered(assets):
    backdrop = BrokenMoonBackdrop.load(assets)
    backdrop.reveal(instant=True)
    seen = []
    backdrop.subscribe(seen.append)
    assert not backdrop.flaring and backdrop.flare_progress == 0.0 and not backdrop.covered
    backdrop.flare()
    backdrop.flare()
    assert seen == [BackdropEvent.FLARED] and backdrop.flaring            # una sola vez
    widths, veils = [], []
    for step in range(int(T.FLARE_TIME / DT) + 20):
        backdrop.update(DT)
        renderer = RecordingRenderer()
        renderer.size = Vector2(1280, 720)
        backdrop.draw(renderer, backdrop.anchor)
        backdrop.overlay.draw(renderer, backdrop.anchor)
        halos = [entry[0].get_width() for entry in renderer.images if entry[2].get("tint") == T.FLARE_TINT]
        widths.append(max(halos, default=0))
        veils.append(renderer.rects[-1][1][3] if renderer.rects else 0)
        if step == int(T.FLARE_TIME / DT * 0.3):
            assert not backdrop.covered and backdrop.flare_progress == pytest.approx(0.3, abs=0.02)
    assert widths == sorted(widths) and widths[-1] > widths[len(widths) // 4] > 0     # el halo solo crece
    assert veils == sorted(veils) and veils[0] == 0 and veils[-1] == 255      # y el velo sube hasta cubrir
    assert backdrop.covered and backdrop.flare_progress == 1.0
    last = renderer.rects[-1]
    assert last[0].size == (1280, 720) and tuple(last[1][:3]) == Config.ENDING_FADE_COLOR


def test_flare_light_comes_from_the_moon(assets):
    backdrop = BrokenMoonBackdrop.load(assets)
    backdrop.reveal(instant=True)
    renderer = RecordingRenderer()
    backdrop.draw(renderer, backdrop.anchor)
    center = backdrop.moon_screen(renderer.size)
    assert abs(center.x - 640) < 60 and abs(center.y - 306) < 60       # donde está la luna en el PNG
    assert BrokenMoonBackdrop(backdrop.image, backdrop.glow.source).moon_screen(Vector2(1280, 720)) == Vector2(640, 360)


def test_frog_death_starts_the_flare_and_the_fight_clears_when_covered(assets):
    world, field, player, fight, backdrop, void = _fight_with_backdrop(assets)
    seen = []
    backdrop.subscribe(seen.append)
    shard = field.shards[1]
    shard.crack()
    _steps(world, 5)
    _kill(fight.frog, player)
    assert fight.finished and backdrop.flaring and seen == [BackdropEvent.FLARED]
    assert fight.clear_pause == 0.0 and not fight.cleared
    _steps(world, int((T.DISSOLVE_TIME + 0.3) / DT))
    assert not fight.frog.alive and not backdrop.covered
    assert not fight.cleared                                           # la rana ya se deshizo, pero la luz aún no cubre todo
    _steps(world, int(T.FLARE_TIME / DT))
    assert backdrop.covered and fight.cleared
    assert shard.state is ShardState.CRACKED                           # las piezas ya no caen mientras la luz crece
    player.position = Vector2(player.position.x, field.void_y + 200.0)
    _steps(world, 10)
    assert player.health.alive and not void.triggered                  # ni el vacío derrota ya


def test_flare_completes_the_level_once_and_only_once(assets):
    level = _arena_level(assets)
    events = []
    level.events.subscribe(events.append)
    fight = level.encounter.fight
    backdrop = level.arena.backdrop
    level.player.health.locked = True
    _kill(fight.frog, level.player)
    covered_at = None
    for _ in range(int((T.FLARE_TIME + 3.0) / DT)):
        level.world.update(DT)
        if any(isinstance(event, LevelCompleted) for event in events) and covered_at is None:
            covered_at = backdrop.flare_progress
    completed = [event for event in events if isinstance(event, LevelCompleted)]
    assert len(completed) == 1 and covered_at == 1.0                   # cuando la pantalla ya estaba cubierta
    assert level.encounter.phase == "despejado"


def test_challenge_flare_completes_the_level_too(assets):
    level = BossThreeArenaLevel(assets, RecordingInput())
    events = []
    level.events.subscribe(events.append)
    level.world.update(DT)
    level.player.health.locked = True
    _kill(level.fight.frog, level.player)
    _steps(level.world, int((T.FLARE_TIME + 3.0) / DT))
    assert len([event for event in events if isinstance(event, LevelCompleted)]) == 1 and level.arena.backdrop.covered


# ---------------------------------------------------------------------- oyentes: sonido y cámara

def test_moon_audio_reacts_to_shards_and_backdrop(assets, sounds):
    world, field, arena = moon_world(assets)
    backdrop = BrokenMoonBackdrop.load(assets)
    MoonAudio(sounds).bind(field, backdrop)
    shard = field.shards[1]
    shard.crack()
    assert sounds.played == [SoundCue.CRYSTAL_BREAK]
    _steps(world, int(T.MOON_CRACK_WARNING / DT) + 5)
    assert shard.state is ShardState.FALLING and sounds.played[-1] == SoundCue.STONE_RUMBLE
    backdrop.shatter()
    assert sounds.played[-2:] == [SoundCue.CRYSTAL_BREAK, SoundCue.HEAVY_CRASH]
    backdrop.flare()
    assert sounds.played[-1] == SoundCue.TRANSFORMATION


def test_moon_feedback_shakes_the_camera_when_a_piece_falls(assets):
    world, field, arena = moon_world(assets)
    backdrop = BrokenMoonBackdrop.load(assets)
    MoonFeedback(world).bind(field, backdrop)
    shard = field.shards[1]
    shard.crack()
    crack = world.take_trauma()
    assert 0 < crack < 0.2                                             # al agrietarse, apenas un temblorcito
    _steps(world, int(T.MOON_CRACK_WARNING / DT) + 5)
    fall = world.take_trauma()
    assert fall > crack and fall == pytest.approx(0.22)                # al caer, un temblor claro
    backdrop.shatter()
    assert world.take_trauma() >= 0.6
    backdrop.flare()
    assert world.take_quake() > 0                                       # y mientras crece la luz, un temblor sostenido


def test_fight_connects_the_moon_observers(assets):
    world, field, player, fight, backdrop, void = _fight_with_backdrop(assets)
    world.take_trauma()
    shard = field.shards[1]
    shard.crack()
    assert world.take_trauma() > 0                                      # ``FrogFight`` enganchó ``MoonFeedback``
    assert backdrop.listeners and shard.listeners


# ---------------------------------------------------------------------- del resplandor a la mañana

@pytest.fixture
def story(tmp_path):
    '''El juego real en el piso 3, con el jugador ya dentro de la arena (la pelea empezó).'''
    game = Game(records=ChallengeRecords(tmp_path / "records.json"))
    driver = Driver(game, tmp_path / "records.json")
    game.flow.start("piso3")
    driver.steps(5)
    level = driver.scene.level
    arena = level.arena
    level.player.position = Vector2(arena.entry_x + 20.0, arena.bounds.floor_y - Player.BODY_HEIGHT)
    driver.steps(4)
    assert level.encounter.fight is not None
    yield driver, level
    game.renderer.close()
    pygame.quit()


def test_the_ending_starts_already_covered_by_the_light(story):
    driver, level = story
    flow = driver.game.flow
    flow.play_ending()
    transition = driver.game.scenes.transition
    assert isinstance(transition, FadeTransition) and transition.out_time == Config.ENDING_FADE_OUT_TIME == 0.0
    assert transition.color == Config.ENDING_FADE_COLOR and transition.opacity == 1.0     # cubierta desde el primer cuadro
    driver.steps(1)
    assert transition.swapped and isinstance(driver.scene, VignetteScene) and transition.opacity == 1.0
    driver.game.draw()
    assert driver.wait_for(VignetteScene, limit=6)                      # y la luz se retira dejando ver la viñeta


def test_flare_hands_off_to_the_morning_vignettes_seamlessly(story):
    driver, level = story
    level.player.health.locked = True
    backdrop = level.arena.backdrop
    _kill(level.encounter.fight.frog, level.player)
    for step in range(int((T.FLARE_TIME + 2.0) / DT)):
        driver.steps(1)
        if step % 20 == 0:
            driver.game.draw()
        if driver.game.scenes.transitioning:
            break
    driver.game.draw()
    transition = driver.game.scenes.transition
    assert transition is not None and backdrop.covered
    assert level.arena.backdrop.overlay.veil.alpha == 255              # lo último que se vio: la luz cubría todo
    assert transition.opacity == 1.0 and transition.color == Config.ENDING_FADE_COLOR     # el mismo color, sin salto
    assert driver.wait_for(VignetteScene, limit=6)
    assert driver.game.flow.session.mode is not None


def test_dying_during_the_flare_does_not_break_the_flow(story):
    driver, level = story
    _kill(level.encounter.fight.frog, level.player)
    driver.steps(int(1.0 / DT))
    assert level.arena.backdrop.flaring and not level.arena.backdrop.covered
    driver.kill_player(level.player)
    events = []
    level.events.subscribe(events.append)
    for step in range(int(8.0 / DT)):
        driver.steps(1)
        if step % 40 == 0:
            driver.game.draw()
    assert not driver.game.scenes.transitioning
    assert isinstance(driver.scene, (GameOverScene, VignetteScene))     # o la derrota o el final: nunca los dos a medias
    assert len(driver.game.scenes.stack) == 1
    assert len([event for event in events if isinstance(event, (PlayerDied, LevelCompleted))]) <= 2


def test_abandoning_during_the_flare_goes_back_to_the_menu(story):
    driver, level = story
    level.player.health.locked = True
    _kill(level.encounter.fight.frog, level.player)
    driver.steps(int(1.0 / DT))
    driver.game.flow.pause_now()
    driver.steps(2)
    assert isinstance(driver.scene, PauseScene)
    frozen = level.arena.backdrop.flare_time
    driver.steps(30)
    assert level.arena.backdrop.flare_time == frozen                    # la pausa congela el resplandor
    driver.game.flow.abandon()
    assert driver.wait_for(MainMenuScene, limit=6)
    assert driver.game.flow.session.mode is None
